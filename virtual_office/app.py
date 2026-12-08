import base64
import csv
import io
import json
import math
import urllib.error
import urllib.request
import time
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
FILES = {
    "agents": DATA / "agents.json",
    "approvals": DATA / "approvals.json",
    "radar": DATA / "radar_results.json",
    "search": DATA / "search_results.json",
    "controller": DATA / "controller_results.json",
    "design": DATA / "design_results.json",
    "content": DATA / "content_drafts.json",
    "report": DATA / "daily_scope_report.csv",
    "template": DATA / "manual_verification_template.csv",
}

st.set_page_config(page_title="Daily Scope | Virtual Office", page_icon="🔷", layout="wide")

st.markdown("""
<style>
.stApp { background: radial-gradient(ellipse at 20% 0%, #18365a 0%, #09182b 48%, #071321 100%); }
.block-container { max-width: 1600px; padding-top: 1.2rem; padding-bottom: 3rem; }
[data-testid="stMetric"] { background: #122b48; border: 1px solid #294b70; border-radius: 14px; padding: 12px; }
[data-testid="stTabs"] button { font-weight: 650; }
.stButton button { border-radius: 10px; }
[data-testid="stExpander"] { border: 1px solid #294766; border-radius: 12px; }
div[data-testid="stAlert"] { border-radius: 12px; }
</style>
""", unsafe_allow_html=True)


def read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return fallback


def write_json(path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def money(value):
    try:
        return f"{float(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "—"


def github_token():
    try:
        return str(st.secrets.get("GITHUB_TOKEN", "")).strip()
    except Exception:
        return ""


def github_api_headers():
    token = github_token()
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "DailyScope-Streamlit",
        "Content-Type": "application/json"
    }


def github_read_json(path, fallback):
    token = github_token()
    if not token:
        return fallback, None, False
    url = f"https://api.github.com/repos/huseyinbicakci/dailyscope/contents/{path}"
    request = urllib.request.Request(url, headers=github_api_headers())
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = json.loads(base64.b64decode(payload["content"]).decode("utf-8"))
        return content, payload.get("sha"), True
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return fallback, None, True
        st.error(f"GitHub verisi okunamadı ({path}): HTTP {exc.code}")
    except Exception as exc:
        st.error(f"GitHub verisi okunamadı ({path}): {exc}")
    return fallback, None, False


def github_write_bytes(path, data, message, current_sha=None):
    token = github_token()
    if not token:
        return False, None
    url = f"https://api.github.com/repos/huseyinbicakci/dailyscope/contents/{path}"
    body = {
        "message": message,
        "content": base64.b64encode(data).decode("ascii"),
        "branch": "main"
    }
    if current_sha:
        body["sha"] = current_sha
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
        method="PUT", headers=github_api_headers())
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            result = json.loads(response.read().decode("utf-8"))
        return True, result.get("content", {}).get("sha")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        st.error(f"GitHub kayıt hatası: HTTP {exc.code} · {detail}")
    except Exception as exc:
        st.error(f"GitHub kayıt hatası: {exc}")
    return False, None


def save_manual_drafts(items, current_sha=None):
    raw = json.dumps(items, ensure_ascii=False, indent=2).encode("utf-8")
    return github_write_bytes("virtual_office/data/manual_drafts.json", raw,
        "Save manually verified Daily Scope drafts", current_sha)


def load_approvals():
    token = github_token()
    if token:
        url = "https://api.github.com/repos/huseyinbicakci/dailyscope/contents/virtual_office/data/approvals.json"
        request = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DailyScope-Streamlit"
        })
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return json.loads(base64.b64decode(payload["content"]).decode("utf-8")), payload.get("sha"), True
        except Exception:
            pass
    return read_json(FILES["approvals"], []), None, False


def save_approvals(items, current_sha=None):
    token = github_token()
    if token:
        url = "https://api.github.com/repos/huseyinbicakci/dailyscope/contents/virtual_office/data/approvals.json"
        body = {
            "message": "Update Daily Scope content approvals",
            "content": base64.b64encode(json.dumps(items, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii"),
            "branch": "main"
        }
        if current_sha:
            body["sha"] = current_sha
        request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="PUT", headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DailyScope-Streamlit",
            "Content-Type": "application/json"
        })
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))
            return True, result.get("content", {}).get("sha")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            st.error(f"GitHub onay kaydı başarısız: HTTP {exc.code} · {detail}")
        except Exception as exc:
            st.error(f"GitHub onay kaydı başarısız: {exc}")
    write_json(FILES["approvals"], items)
    return False, current_sha


def render_office():
    office_html = r"""
<div id="ds-office" style="height:650px;width:100%;border:1px solid #28496d;border-radius:20px;overflow:hidden;position:relative;background:#09182a">
 <div style="position:absolute;z-index:3;left:18px;top:15px;color:#dcecff;font:700 13px Arial;letter-spacing:2px">DAILY SCOPE · HQ</div>
 <div id="ds-hint" style="position:absolute;z-index:3;right:18px;top:15px;color:#dcecff;background:#102a47cc;padding:9px 12px;border:1px solid #426384;border-radius:10px;font:12px Arial">Bir ekibin masasına tıkla · Sürükle: döndür · Tekerlek: yakınlaştır</div>
 <div style="position:absolute;z-index:3;left:18px;bottom:16px;color:#bfd4ec;background:#102a47cc;padding:8px 12px;border-radius:9px;font:11px Arial">7 AJAN · AÇIK OFİS · TOPLANTI ALANI</div>
</div>
<script type="module">
import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js';
const host=document.getElementById('ds-office');
const scene=new THREE.Scene(); scene.background=new THREE.Color('#09182a'); scene.fog=new THREE.Fog('#09182a',24,48);
const camera=new THREE.PerspectiveCamera(43,host.clientWidth/host.clientHeight,.1,100);
camera.position.set(19,21,24); camera.lookAt(0,1.6,0);
const renderer=new THREE.WebGLRenderer({antialias:true}); renderer.setPixelRatio(Math.min(devicePixelRatio,2)); renderer.setSize(host.clientWidth,host.clientHeight); renderer.shadowMap.enabled=true; renderer.shadowMap.type=THREE.PCFSoftShadowMap; renderer.outputColorSpace=THREE.SRGBColorSpace; host.appendChild(renderer.domElement);
scene.add(new THREE.HemisphereLight(0xd9eaff,0x26384d,2.0));
const key=new THREE.DirectionalLight(0xffe7cc,3.0); key.position.set(-8,18,10); key.castShadow=true; key.shadow.mapSize.set(2048,2048); scene.add(key);
const fill=new THREE.PointLight(0x4e9dff,35,35); fill.position.set(8,8,-7); scene.add(fill);
const mat=(color,roughness=.65,metalness=0)=>new THREE.MeshStandardMaterial({color,roughness,metalness});
const wood=mat('#8d684d'), dark=mat('#23364b'), steel=mat('#687d91',.35,.7), glass=new THREE.MeshPhysicalMaterial({color:'#6fa8d4',roughness:.15,metalness:.1,transparent:true,opacity:.25});
function box(w,h,d,m,x,y,z){const o=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),m);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;scene.add(o);return o;}
function cyl(rt,rb,h,m,x,y,z){const o=new THREE.Mesh(new THREE.CylinderGeometry(rt,rb,h,20),m);o.position.set(x,y,z);o.castShadow=true;scene.add(o);return o;}
// open-top architectural shell: no roof or ceiling, so every agent remains visible
box(30,.55,22,mat('#b8c7d3'),0,-.35,0);
box(30,.12,22,mat('#dce5ec'),0,-.03,0);
// low perimeter walls keep the studio defined without hiding the team
box(30,2.7,.32,mat('#28445f'),0,1.25,-11);
box(.32,2.7,22,mat('#28445f'),-15,1.25,0);
box(.32,2.7,22,mat('#28445f'),15,1.25,0);
// rear panoramic glass, slim dark frames and warm architectural fins
for(let x=-11;x<=11;x+=5.5){
 box(4.8,2.35,.10,glass,x,2.0,-10.78);
 box(4.9,.10,.16,steel,x,0.88,-10.68);
 box(.10,2.4,.16,steel,x,2.0,-10.68);
 box(.10,2.8,.12,wood,x+2.52,1.3,-10.55);
}
for(let x=-13;x<=13;x+=2.6){box(.10,2.5,.14,mat('#9bb2c5'),x,1.25,-10.45);}
for(let x=-10;x<=10;x+=5){box(3,.08,1.1,mat('#e6edf5'),x,9,0);cyl(.05,.05,.35,mat('#d5e5f6'),x,8.65,0);}
// central aisle runner
box(4,.035,17,mat('#344b61'),0,.0,0);
// plant helper
function plant(x,z){cyl(.48,.55,.65,mat('#8a6448'),x,.35,z);for(let i=0;i<7;i++){const leaf=new THREE.Mesh(new THREE.ConeGeometry(.18,1.3,8),mat(i%2?'#3c8a70':'#2f755e'));leaf.position.set(x+Math.sin(i)*.35,1.25+Math.cos(i)*.12,z+Math.cos(i)*.35);leaf.rotation.z=Math.sin(i)*.5;scene.add(leaf);}}
plant(-13,-8);plant(13,-8);plant(-13,8);plant(13,8);
// meeting table
const meeting=box(4.2,.25,2.3,wood,0,.95,-7.2);
for(const [x,z] of [[-2.5,-8.5],[2.5,-8.5],[-2.5,-6],[2.5,-6]]){box(.85,1.1,.85,mat('#526b83'),x,.55,z);}
// agent desks
const names=['RADAR','SEARCH','CONTROLLER','DESIGNER','CONTENT','MANAGER','REPORTING'];
const colors=['#39a6d8','#5c9bdb','#3d78b9','#a47bd4','#d18aab','#d7a45b','#59b89a'];
const deskMeshes=[];
function avatar(x,z,color){
 const skin=mat('#c99575'), shirt=mat(color), pants=mat('#273c56');
 cyl(.24,.24,.72,shirt,x,.92,z+.82);
 const head=new THREE.Mesh(new THREE.SphereGeometry(.23,20,16),skin);head.position.set(x,1.48,z+.82);head.castShadow=true;scene.add(head);
 const hair=new THREE.Mesh(new THREE.SphereGeometry(.235,16,10,0,Math.PI*2,0,Math.PI*.55),mat('#263344'));hair.position.set(x,1.57,z+.82);scene.add(hair);
 const armGeo=new THREE.CylinderGeometry(.075,.09,.48,10);
 for(const side of [-1,1]){const arm=new THREE.Mesh(armGeo,shirt);arm.position.set(x+side*.31,1.05,z+.48);arm.rotation.z=side*.4;scene.add(arm);}
 box(.34,.58,.3,pants,x,.35,z+.82);
}
names.forEach((name,i)=>{
 const row=Math.floor(i/2), col=i%2;
 const x=col===0?-8.2:8.2, z=-5.2+row*3.45;
 const top=box(4.1,.22,1.75,wood,x,1.15,z);
 for(const dx of [-1.75,1.75])for(const dz of [-.68,.68])box(.12,1.05,.12,steel,x+dx,.55,z+dz);
 box(1.35,.9,.1,dark,x,1.75,z-.58);
 const screen=box(1.12,.66,.04,mat(colors[i],.25,.2),x,1.78,z-.51);
 box(1.02,.035,.025,mat('#dff4ff'),x,1.85,z-.475);
 box(.48,.08,.35,steel,x,1.31,z-.2);
 // keyboard + desk accessories
 box(.95,.045,.3,mat('#d4dce5'),x,1.29,z+.42);
 cyl(.12,.12,.04,mat('#d2a65b'),x+1.45,1.3,z+.42);
 // chair
 cyl(.5,.5,.14,dark,x,1,z+1.85);
 box(.9,.18,.85,mat('#344f6c'),x,1.0,z+1.85);
 box(.9,.95,.18,mat('#344f6c'),x,1.48,z+2.22);
 avatar(x,z,colors[i]);
 // agent name plate
 const plate=box(2.15,.38,.08,mat(colors[i]),x,2.45,z-.9);
 deskMeshes.push({mesh:top,name});
});
// reception / brand wall
box(8,.5,1.2,mat('#315779'),0,.4,9);
box(5,1.4,.16,mat('#0f2238'),0,1.35,8.35);
const sign=document.createElement('div'); sign.textContent='DAILY SCOPE'; sign.style.cssText='position:absolute;z-index:2;left:50%;top:55%;transform:translate(-50%,-50%);color:#e7f4ff;font:bold 22px Arial;letter-spacing:5px;pointer-events:none';host.appendChild(sign);
// light fixtures
// suspended linear lights float above the open studio (no ceiling geometry)
for(const x of [-9,-3,3,9])for(const z of [-7,0,7]){
 const cable=new THREE.Mesh(new THREE.CylinderGeometry(.012,.012,2.0,8),steel);cable.position.set(x,6.9,z);scene.add(cable);
 box(2.4,.10,.42,mat('#f0f5fa'),x,5.85,z);
 const l=new THREE.PointLight(0xd9eaff,10,10);l.position.set(x,5.5,z);scene.add(l);
}
// floor grid subtle
const grid=new THREE.GridHelper(30,30,0x38536d,0x263e55);grid.position.y=-.08;scene.add(grid);
const ray=new THREE.Raycaster(),mouse=new THREE.Vector2();
renderer.domElement.addEventListener('click',e=>{const r=renderer.domElement.getBoundingClientRect();mouse.x=((e.clientX-r.left)/r.width)*2-1;mouse.y=-((e.clientY-r.top)/r.height)*2+1;ray.setFromCamera(mouse,camera);const hit=ray.intersectObjects(deskMeshes.map(d=>d.mesh));if(hit.length){const d=deskMeshes.find(x=>x.mesh===hit[0].object);document.getElementById('ds-hint').textContent='Seçilen ajan: '+d.name;}});
let drag=false,lastX=0,lastY=0;renderer.domElement.addEventListener('pointerdown',e=>{drag=true;lastX=e.clientX;lastY=e.clientY;renderer.domElement.setPointerCapture(e.pointerId)});renderer.domElement.addEventListener('pointerup',()=>drag=false);
renderer.domElement.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-lastX,dy=e.clientY-lastY;lastX=e.clientX;lastY=e.clientY;const offset=camera.position.clone();const spherical=new THREE.Spherical().setFromVector3(offset);spherical.theta-=dx*.005;spherical.phi=Math.max(.35,Math.min(1.35,spherical.phi+dy*.004));camera.position.setFromSpherical(spherical);camera.lookAt(0,2,0);});
renderer.domElement.addEventListener('wheel',e=>{e.preventDefault();camera.position.multiplyScalar(e.deltaY>0?1.06:.94);camera.position.clampLength(12,38);camera.lookAt(0,2,0)},{passive:false});
function animate(){requestAnimationFrame(animate);renderer.render(scene,camera)}animate();
new ResizeObserver(()=>{camera.aspect=host.clientWidth/host.clientHeight;camera.updateProjectionMatrix();renderer.setSize(host.clientWidth,host.clientHeight)}).observe(host);
</script>
"""
    components.html(office_html, height=670, scrolling=False)


agents = read_json(FILES["agents"], [])
radar = read_json(FILES["radar"], {"status": "waiting", "shopping_signals": []})
search_data = read_json(FILES["search"], {"status": "waiting", "candidates": []})
controller = read_json(FILES["controller"], {"status": "waiting", "tasks": []})
design_data = read_json(FILES["design"], {"designs": []})
content_data = read_json(FILES["content"], {"drafts": []})
approvals, approvals_sha, approvals_remote = load_approvals()
manual_drafts, manual_drafts_sha, manual_drafts_remote = github_read_json(
    "virtual_office/data/manual_drafts.json", [])
drafts = content_data.get("drafts", []) + manual_drafts
tasks = controller.get("tasks", [])
verified = [x for x in tasks if x.get("status") == "verified"]
pending = [x for x in drafts if next((a.get("status") for a in approvals if a.get("id") == x.get("id")), "pending") == "pending"]

st.title("🔷 Daily Scope")
st.caption("VIRTUAL OFFICE  /  PRODUCT INTELLIGENCE & CONTENT STUDIO")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Ajan", len(agents))
m2.metric("Ürün adayı", len(search_data.get("candidates", [])))
m3.metric("Doğrulanan ürün", len(verified))
m4.metric("Onay bekleyen", len(pending))
st.caption("Araştırma otomasyonu 6 saatte bir çalışır · Instagram yayını manuel onaylıdır.")

tab_names = ["🏢 Ofis", "📡 Radar", "🔎 Search", "🛡️ Controller", "🎨 Designer", "✍️ Content", "📥 Onay Merkezi", "📊 Reporting"]
tabs = st.tabs(tab_names)

with tabs[0]:
    st.subheader("Sanal merkez")
    st.caption("Açık ofis görünümü · Masalara tıklayabilir, sürükleyerek döndürebilir ve tekerlekle yakınlaşabilirsin.")
    render_office()
    st.subheader("Ekip durumu")
    cols = st.columns(4)
    for i, agent in enumerate(agents):
        with cols[i % 4]:
            st.markdown(f"**{agent.get('emoji','')} {agent.get('name','')}**")
            st.caption(agent.get("role", ""))
    st.info("3D ofis görsel çalışma alanıdır. Ajanların gerçek işlem durumları ilgili menü sekmelerinde gösterilir.")

with tabs[1]:
    st.subheader("Social Media Radar")
    st.write("Türkiye'deki trend ve haber sinyallerini keşfeder; satış hacmi veya ürün fiyatı iddiasında bulunmaz.")
    if radar.get("status") == "ok":
        a,b = st.columns(2)
        a.metric("Keşif sinyali", len(radar.get("shopping_signals", [])))
        b.metric("Başarılı kaynak", radar.get("source_count_ok", 0))
        st.caption(f"Son tarama (UTC): {radar.get('checked_at_utc','—')}")
        sources = radar.get("source_status", [])
        if sources:
            st.dataframe([{"Kaynak":x.get("source"),"Durum":"Başarılı" if x.get("status")=="ok" else "Erişim hatası","Kayıt":x.get("items",0),"Hata":x.get("error","")} for x in sources],use_container_width=True,hide_index=True)
        signals = radar.get("shopping_signals", [])
        cats = sorted({cat for x in signals for cat in x.get("categories",[])})
        selected = st.multiselect("Kategori filtresi", cats, default=cats, key="radar_categories")
        filtered = [x for x in signals if set(x.get("categories",[])) & set(selected)]
        st.caption(f"{len(filtered)} sinyal listeleniyor")
        st.dataframe([{"Başlık":x.get("query",""),"Kategori":", ".join(x.get("categories",[])),"Tür":x.get("signal_type",""),"Alışveriş ipucu":x.get("buying_intent_hint",False),"Öncelik":x.get("opportunity_score",0),"Tarih":x.get("published","")} for x in filtered],use_container_width=True,hide_index=True)
        st.caption(radar.get("methodology",""))
    else:
        st.warning("Radar henüz başarılı bir tarama kaydetmedi.")
    st.caption(radar.get("limitations",""))

with tabs[2]:
    st.subheader("Search · Ürün araştırma kuyruğu")
    candidates = search_data.get("candidates", [])
    st.metric("Filtrelenmiş ürün adayı", len(candidates))
    st.caption(f"Son hazırlama (UTC): {search_data.get('checked_at_utc','—')}")
    if candidates:
        for i,item in enumerate(candidates,1):
            with st.expander(f"{i}. {item.get('query','Ürün adayı')} · {', '.join(item.get('categories',[]))}"):
                st.write(item.get("verification_status","Doğrulama bekliyor"))
                if item.get("discovery_url"):
                    st.markdown(f"[Keşif kaynağını aç]({item['discovery_url']})")
                for retailer in item.get("retailer_searches",[]):
                    st.markdown(f"- [{retailer.get('retailer','Mağazada ara')}]({retailer.get('url','#')})")
    else:
        st.info("Satın alma niyeti filtresinden geçen ürün adayı bulunamadı. Gürültülü haberleri listelememek için boş kuyruk tercih edilir.")
    st.caption(search_data.get("limitations",""))

with tabs[3]:
    st.subheader("Controller · Ürün doğrulama")
    a,b,c = st.columns(3)
    a.metric("Kontrol edilen", len(tasks))
    b.metric("Doğrulanan", len(verified))
    c.metric("Manuel kontrol", len(tasks)-len(verified))
    if tasks:
        for task in tasks:
            v = task.get("verification",{})
            label = "Doğrulandı" if task.get("status")=="verified" else "Manuel kontrol gerekli"
            with st.expander(f"{task.get('id')} · {task.get('query','')} · {label}"):
                if task.get("status")=="verified":
                    st.write(f"**Ürün:** {v.get('product_name')}")
                    st.write(f"**Varyant:** {v.get('variant')} · **Satıcı:** {v.get('seller')}")
                    st.write(f"**Fiyat:** {money(v.get('price_try'))} TL · **Stok:** {v.get('availability')}")
                    if v.get("product_url"): st.markdown(f"[Ürün sayfasını aç]({v['product_url']})")
                else:
                    st.caption(v.get("evidence_note","Ürün bilgisi doğrulanamadı."))
                for check in task.get("automated_checks",[]):
                    st.write(f"{check.get('retailer')}: {check.get('fetch_status')} · Yapılandırılmış ürün: {check.get('products_found',0)}")
                for retailer in task.get("retailer_searches",[]):
                    st.markdown(f"- [{retailer.get('retailer')}]({retailer.get('url','#')})")
    else:
        st.info("Kontrol kuyruğu henüz boş.")
    st.caption(controller.get("limitations",""))
    st.divider()
    st.markdown("**Manuel doğrulama ile içerik üret**")
    st.write("Mağazada bizzat kontrol ettiğin ürünün bilgilerini CSV şablonuna yaz. Yalnızca izin verilen mağaza alan adları ve stokta olan ürünler kabul edilir.")
    if FILES["template"].exists():
        st.download_button("CSV şablonunu indir",FILES["template"].read_bytes(),file_name="daily_scope_manual_verification.csv",mime="text/csv")
    uploaded = st.file_uploader("Doldurulmuş CSV'yi yükle",type=["csv"],key="manual_csv")
    if uploaded:
        try:
            rows = list(csv.DictReader(io.StringIO(uploaded.getvalue().decode("utf-8-sig"))))
            valid, rejected = [], []
            allowed = ("trendyol.com","amazon.com.tr","hepsiburada.com")
            for row in rows:
                required = ["product_url","product_name","variant","seller","price_try","availability","checked_at_utc"]
                url = (row.get("product_url") or "").strip()
                parsed = urlparse(url)
                host = (parsed.hostname or "").lower()
                host_ok = parsed.scheme=="https" and any(host==d or host.endswith("."+d) for d in allowed)
                raw = (row.get("price_try") or "").strip().replace(" ","")
                if "," in raw and "." in raw:
                    raw = raw.replace(".","").replace(",",".") if raw.rfind(",")>raw.rfind(".") else raw.replace(",","")
                elif "," in raw: raw=raw.replace(",",".")
                try: price=float(raw)
                except ValueError: price=-1
                if any(not (row.get(k) or "").strip() for k in required) or not host_ok or not math.isfinite(price) or price<=0 or (row.get("availability") or "").strip().lower()!="in_stock":
                    rejected.append(row); continue
                row["_price"]=price
                valid.append(row)
            st.caption(f"{len(valid)} uygun · {len(rejected)} reddedilen satır")
            if rejected: st.warning("Eksik alan, geçersiz fiyat/URL veya stokta olmayan ürün satırları atlandı.")
            for i,row in enumerate(valid):
                st.markdown(f"**{row['product_name']}** · {row['variant']} · {money(row['_price'])} TL")
                photo=st.file_uploader("Ürün fotoğrafı (isteğe bağlı)",type=["png","jpg","jpeg","webp"],key=f"photo_{i}")
                caption=f"🔎 Günün ürün keşfi: {row['product_name']}\nVaryant: {row['variant']}\nKontrol edilen fiyat: {money(row['_price'])} TL\nSatıcı: {row['seller']}\nKontrol zamanı (UTC): {row['checked_at_utc']}\n\nÜrün bağlantısı: {row['product_url']}\n#ürünkeşfi #alışveriş #fiyataraştırması"
                st.text_area("Caption",caption,height=150,key=f"manual_caption_{i}")
                image=Image.new("RGB",(1080,1350),"#F7E7EB"); draw=ImageDraw.Draw(image)
                try:
                    fb=ImageFont.truetype("DejaVuSans-Bold.ttf",48); fr=ImageFont.truetype("DejaVuSans.ttf",28); fs=ImageFont.truetype("DejaVuSans.ttf",22); fp=ImageFont.truetype("DejaVuSans-Bold.ttf",76)
                except OSError: fb=fr=fs=fp=ImageFont.load_default()
                draw.rounded_rectangle((48,48,1032,1302),radius=42,fill="#FFF9FA")
                draw.text((90,88),"DAILY SCOPE",font=fb,fill="#71384F")
                draw.text((90,160),"GÜNÜN ÜRÜN KEŞFİ",font=fr,fill="#956779")
                draw.rounded_rectangle((90,225,990,690),radius=32,fill="#F4DDE4")
                if photo:
                    try:
                        source=Image.open(photo).convert("RGB")
                        image.paste(ImageOps.fit(source,(860,425),method=Image.Resampling.LANCZOS),(115,245))
                    except Exception: draw.text((540,450),"Fotoğraf okunamadı",anchor="mm",font=fr,fill="#956779")
                else: draw.text((540,450),"ÜRÜN FOTOĞRAFI EKLE",anchor="mm",font=fb,fill="#956779")
                draw.text((90,745),row["product_name"][:48],font=fb,fill="#54283B")
                draw.text((90,840),row["variant"][:65],font=fr,fill="#805568")
                draw.text((90,950),"KONTROL EDİLEN FİYAT",font=fs,fill="#805568")
                draw.text((90,1000),f"{money(row['_price'])} TL",font=fp,fill="#6F2947")
                draw.text((90,1165),f"Satıcı: {row['seller'][:55]}",font=fs,fill="#805568")
                draw.text((90,1220),f"Kontrol: {row['checked_at_utc'][:32]} UTC",font=fs,fill="#805568")
                buf=io.BytesIO(); image.save(buf,format="PNG",optimize=True)
                st.image(buf.getvalue(),caption="1080 × 1350 paylaşım taslağı")
                st.download_button("PNG görselini indir",buf.getvalue(),file_name=f"daily_scope_{i+1}.png",mime="image/png",key=f"manual_png_{i}")
                st.download_button("Caption TXT indir",caption.encode("utf-8"),file_name=f"daily_scope_{i+1}_caption.txt",mime="text/plain",key=f"manual_txt_{i}")
                if st.button("Onay merkezine gönder", key=f"submit_manual_{i}", type="primary"):
                    if not github_token():
                        st.error("Önce Streamlit Secrets içinde GITHUB_TOKEN tanımlanmalı.")
                    else:
                        draft_id = f"DS-MANUAL-{int(time.time())}-{i+1}"
                        image_name = f"{draft_id.lower()}.png"
                        image_rel = f"generated_posts/{image_name}"
                        image_bytes = buf.getvalue()
                        image_path = DATA / image_rel
                        image_path.parent.mkdir(parents=True, exist_ok=True)
                        image_path.write_bytes(image_bytes)
                        image_ok, _ = github_write_bytes(
                            f"virtual_office/data/{image_rel}", image_bytes,
                            f"Add manual Daily Scope image {draft_id}"
                        )
                        if image_ok:
                            new_draft = {
                                "id": draft_id,
                                "title": row["product_name"],
                                "caption": caption,
                                "product_url": row["product_url"],
                                "image_file_png": image_rel,
                                "image_status": "design_ready",
                                "approval_status": "pending_human_approval",
                                "note": "Kullanıcı tarafından manuel doğrulandı. Yayından önce fiyat ve stok yeniden kontrol edilmeli."
                            }
                            updated = [x for x in manual_drafts if x.get("id") != draft_id] + [new_draft]
                            saved, new_sha = save_manual_drafts(updated, manual_drafts_sha)
                            if saved:
                                st.success("Taslak kalıcı olarak kaydedildi ve Onay Merkezi'ne eklendi.")
                                st.rerun()
                            else:
                                st.error("Görsel GitHub'a kaydedildi ancak taslak listesi kaydedilemedi. Tekrar dene.")
                        else:
                            st.error("Görsel GitHub'a kaydedilemedi; taslak onay kuyruğuna eklenmedi.")
            if valid:
                st.info("Manuel CSV yüklemeleri mevcut Streamlit oturumunda işlenir; kalıcı ürün arşivi olarak kaydedilmez.")
        except Exception as exc:
            st.error(f"CSV okunamadı: {exc}")

with tabs[4]:
    st.subheader("Designer · Görsel stüdyosu")
    designs=design_data.get("designs",[])
    if designs:
        for design in designs:
            png=DATA / design.get("image_file_png","")
            svg=DATA / design.get("image_file","")
            with st.expander(design.get("title","Görsel taslağı")):
                if png.exists():
                    st.image(png.read_bytes(),caption="1080 × 1350 PNG · Otomatik ürün fotoğrafı içermez")
                    st.download_button("PNG indir",png.read_bytes(),file_name=png.name,mime="image/png",key=f"designer_png_{design.get('id')}")
                elif svg.exists():
                    st.code(svg.read_text(encoding="utf-8"),language="xml")
                else: st.warning("Görsel dosyası bulunamadı.")
                if design.get("product_url"): st.markdown(f"[Ürün sayfası]({design['product_url']})")
    else:
        st.info("Doğrulanmış ürün olmadığı için otomatik tasarım kuyruğu boş. Controller sekmesindeki manuel CSV akışıyla görsel hazırlayabilirsin.")
    st.caption(design_data.get("limitations",""))

with tabs[5]:
    st.subheader("Content Studio · Caption & hashtag")
    if drafts:
        for draft in drafts:
            status=next((a.get("status") for a in approvals if a.get("id")==draft.get("id")),"pending")
            with st.expander(f"{draft.get('title','İçerik taslağı')} · {'Onaylandı' if status=='approved' else 'Reddedildi' if status=='rejected' else 'Bekliyor'}"):
                st.text_area("Paylaşım açıklaması",draft.get("caption",""),height=190,key=f"caption_{draft.get('id')}")
                st.download_button("Caption TXT indir",draft.get("caption","").encode("utf-8"),file_name=f"{draft.get('id','daily_scope')}_caption.txt",mime="text/plain",key=f"caption_dl_{draft.get('id')}")
                image_path=DATA / draft.get("image_file_png","")
                if image_path.exists():
                    st.image(image_path.read_bytes(),caption="Hazır görsel taslağı")
                    st.download_button("PNG indir",image_path.read_bytes(),file_name=image_path.name,mime="image/png",key=f"content_png_{draft.get('id')}")
                st.caption(draft.get("note",""))
    else:
        st.info("Henüz otomatik doğrulanmış ürün için caption oluşturulmadı. Manuel ürün hazırlığı Controller sekmesinde.")

with tabs[6]:
    st.subheader("Onay Merkezi · İçerik inceleme ve karar")
    st.write("Yayınlanmaya hazır taslakları burada görseli, açıklaması ve ürün bağlantısıyla inceleyip onaylayabilir veya reddedebilirsin.")
    st.warning("Onay, Instagram'da yayınlama anlamına gelmez. Bu ekran yalnızca taslağı onaylar veya reddeder.")
    st.caption("Manuel CSV ürünleri ve otomatik doğrulanmış ürün taslakları bu kuyruğa birlikte gelir.")
    status_filter = st.selectbox("Gösterilecekler", ["Tümü", "Onay bekleyenler", "Onaylananlar", "Reddedilenler"], key="approval_filter")
    if drafts:
        for draft in drafts:
            did=draft.get("id")
            current=next((a.get("status") for a in approvals if a.get("id")==did),"pending")
            if status_filter == "Onay bekleyenler" and current != "pending": continue
            if status_filter == "Onaylananlar" and current != "approved": continue
            if status_filter == "Reddedilenler" and current != "rejected": continue
            with st.container(border=True):
                st.markdown(f"**{draft.get('title','İçerik')}**")
                st.caption(f"Durum: { {'pending':'Onay bekliyor','approved':'Onaylandı','rejected':'Reddedildi'}.get(current,current) } · {did}")
                preview_path = DATA / draft.get("image_file_png", "")
                if preview_path.exists():
                    st.image(preview_path.read_bytes(), caption="İncelenecek paylaşım görseli", width=420)
                st.text_area("Paylaşım açıklaması", draft.get("caption", ""), height=150, key=f"approval_caption_{did}")
                if draft.get("product_url"): st.markdown(f"[Ürün sayfasını aç]({draft['product_url']})")
                if current=="pending":
                    left,right=st.columns(2)
                    if left.button("Taslağı onayla",key=f"approve_{did}",type="primary"):
                        approvals=[a for a in approvals if a.get("id")!=did]+[{"id":did,"status":"approved"}]
                        approvals_remote, approvals_sha = save_approvals(approvals, approvals_sha)
                        if approvals_remote:
                            st.success("Onay GitHub'a kalıcı olarak kaydedildi. Instagram'a gönderilmedi.")
                        else:
                            st.warning("Onay yalnızca uygulama dosyasına kaydedildi. Kalıcı kayıt için GITHUB_TOKEN secret ekle.")
                        st.rerun()
                    if right.button("Taslağı reddet",key=f"reject_{did}"):
                        approvals=[a for a in approvals if a.get("id")!=did]+[{"id":did,"status":"rejected"}]
                        approvals_remote, approvals_sha = save_approvals(approvals, approvals_sha)
                        if approvals_remote:
                            st.success("Red kararı GitHub'a kaydedildi.")
                        else:
                            st.warning("Red kararı yalnızca uygulama dosyasına kaydedildi. Kalıcı kayıt için GITHUB_TOKEN secret ekle.")
                        st.rerun()
                else:
                    if current == "approved":
                        st.success("Bu taslak onaylandı. Görsel ve açıklama hazır; Instagram'a manuel yükleme için aşağıdaki bağlantıyı kullan.")
                        st.link_button("Instagram'ı aç · Paylaşımı manuel yap", "https://www.instagram.com/")
                        image_for_share = DATA / draft.get("image_file_png", "")
                        if image_for_share.exists():
                            st.download_button("Onaylı PNG'yi indir", image_for_share.read_bytes(),
                                file_name=f"{did}.png", mime="image/png", key=f"approved_png_{did}")
                        st.download_button("Onaylı açıklamayı indir", draft.get("caption", "").encode("utf-8"),
                            file_name=f"{did}_caption.txt", mime="text/plain", key=f"approved_caption_{did}")
                    if st.button("Durumu sıfırla",key=f"reset_{did}"):
                        approvals=[a for a in approvals if a.get("id")!=did]
                        approvals_remote, approvals_sha = save_approvals(approvals, approvals_sha)
                        if not approvals_remote:
                            st.warning("Durum sıfırlama yalnızca uygulama dosyasına kaydedildi; kalıcı kayıt için GITHUB_TOKEN secret ekle.")
                        st.rerun()
    else:
        st.info("Onay kuyruğu boş. Otomatik doğrulanan ürünler içerik taslağına dönüştüğünde burada görünecek.")
    if github_token():
        st.success("GitHub kalıcı onay bağlantısı etkin." if approvals_remote else "GitHub token tanımlı ancak okuma başarısız oldu; erişim izinlerini kontrol et.")
    else:
        st.warning("Kalıcı onay kaydı henüz etkin değil. Streamlit Community Cloud → App settings → Secrets bölümüne GITHUB_TOKEN eklenmeli (repo Contents: Read and write).")

with tabs[7]:
    st.subheader("Reporting · Operasyon raporu")
    if FILES["report"].exists():
        st.download_button("Günlük raporu indir (CSV)",FILES["report"].read_bytes(),file_name="daily_scope_report.csv",mime="text/csv")
        try:
            import pandas as pd
            report=pd.read_csv(FILES["report"])
            st.dataframe(report,use_container_width=True,hide_index=True)
        except Exception:
            st.caption("Rapor dosyası indirilebilir; önizleme için pandas gerekebilir.")
    else: st.info("Henüz rapor dosyası üretilmedi.")
    st.markdown("**Son çalışma bilgileri**")
    st.write({"Radar":radar.get("checked_at_utc"),"Search":search_data.get("checked_at_utc"),"Controller":controller.get("checked_at_utc"),"İçerik taslağı":content_data.get("checked_at_utc")})

st.divider()
st.caption("Daily Scope · Güvenli mod: otomatik Instagram yayını kapalıdır. Ürün fiyatı/stok bilgisi doğrulanmadan paylaşım iddiası oluşturulmaz.")
