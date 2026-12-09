import base64
import json
import urllib.error
import urllib.request
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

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
:root { --ds-bg:#071426; --ds-panel:#10243d; --ds-panel2:#172f4d; --ds-line:#294766; --ds-text:#f3f7fc; --ds-muted:#b6c7d9; --ds-accent:#77b8f5; }
.stApp { background: radial-gradient(ellipse at 15% 0%,#19395d 0%,#0b1c32 48%,#061221 100%); color:var(--ds-text); }
.block-container { max-width:1500px; padding-top:1.35rem; padding-bottom:3rem; }
h1,h2,h3,h4,p,li,label,span,small { color:inherit; }
h1,h2,h3,h4 { color:#f4f8ff !important; letter-spacing:-.015em; }
[data-testid="stHeader"] { background:transparent; }
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li { color:#e2ebf5; }
[data-testid="stMetric"] { background:linear-gradient(145deg,#173452,#10243c); border:1px solid #315575; border-radius:18px; padding:16px 18px; box-shadow:0 8px 26px rgba(0,0,0,.18); }
[data-testid="stMetricLabel"] { color:#b8cce0 !important; font-weight:650; }
[data-testid="stMetricValue"] { color:#ffffff !important; }
[data-testid="stTabs"] button { color:#c3d3e4; font-weight:700; padding:12px 16px; }
[data-testid="stTabs"] button[aria-selected="true"] { color:#ffffff; border-bottom-color:#78b9f5; }
.stButton button, .stDownloadButton button { border-radius:12px; border:1px solid #42678c; background:#183451; color:#f6f9fd; font-weight:700; min-height:44px; }
.stButton button:hover, .stDownloadButton button:hover { border-color:#8bc5fa; color:#fff; background:#21486d; }
.stButton button[kind="primary"] { background:linear-gradient(135deg,#2879bd,#15518b); color:#fff; border:1px solid #68b3ef; }
[data-testid="stExpander"] { border:1px solid #315575; border-radius:16px; background:#10243d; color:#f2f6fb; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p { color:#f2f6fb !important; }
div[data-testid="stAlert"] { border-radius:14px; border:1px solid #365a7b; background:#142c47; color:#eff6ff; }
div[data-testid="stAlert"] p { color:#eff6ff !important; }
[data-testid="stVerticalBlockBorderWrapper"] { border-color:#315575 !important; border-radius:20px !important; background:linear-gradient(145deg,#122a45,#0e2036); box-shadow:0 10px 30px rgba(0,0,0,.18); }
[data-testid="stTextArea"] textarea, [data-testid="stTextInput"] input { background:#091a2d !important; border:1px solid #3b5e7e !important; border-radius:12px; color:#f5f8fc !important; }
[data-testid="stTextArea"] label, [data-testid="stTextInput"] label { color:#d6e3f0 !important; }
a { color:#8bc7ff !important; font-weight:650; }
.ds-kicker { color:#8bc7ff; font-size:12px; letter-spacing:2.5px; font-weight:800; }
.ds-subtle { color:#b5c9dd; font-size:13px; }
/* Approval price cards: dark surface with high-contrast white text */
.ds-price-row { display:flex; justify-content:space-between; gap:12px; padding:11px 13px; margin:7px 0; border-radius:11px; background:#1b3857; border:1px solid #355c7e; }
.ds-price-store { color:#f2f7fd; font-weight:700; }
.ds-price-condition { display:block; color:#c0d0e0; font-size:12px; font-weight:400; }
.ds-price-value { color:#9bd0ff; white-space:nowrap; font-weight:800; }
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



def approval_preview(image_bytes, draft):
    """Hide stale comparison-price artwork for discovery-only approval drafts."""
    if draft.get("image_mode") != "discovery_no_price":
        return image_bytes
    image = Image.open(BytesIO(image_bytes)).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((42, 812, 1038, 1302), radius=34, fill="#FFF9FB")
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 54)
        body_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 31)
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 23)
    except OSError:
        title_font = body_font = small_font = ImageFont.load_default()
    draw.rounded_rectangle((76, 858, 1004, 1005), radius=30, fill="#C9005B")
    draw.text((118, 900), "ÜRÜNÜ KEŞFET", font=title_font, fill="white")
    draw.rounded_rectangle((76, 1030, 1004, 1192), radius=26, fill="#FCEAF0", outline="#F1C5D5", width=3)
    draw.text((112, 1062), "Hyaluron + deniz yosunu özlü bakım", font=body_font, fill="#4A2035")
    draw.text((112, 1122), "400 ml · Normal ve kuru saçlar için", font=small_font, fill="#65364B")
    draw.text((80, 1230), "Fiyat karşılaştırması bu paylaşımda yer almıyor.", font=small_font, fill="#65364B")
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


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



def remove_resolved_draft(draft_id, approvals, approvals_sha):
    """Remove a decided item from the live queue; do not keep an approval/rejection archive."""
    token = github_token()
    targets = [
        ("virtual_office/data/manual_drafts.json", []),
        ("virtual_office/data/content_drafts.json", {"drafts": []}),
        ("virtual_office/data/design_results.json", {"designs": []}),
    ]
    for remote_path, fallback in targets:
        data, sha, remote_ok = github_read_json(remote_path, fallback)
        if token and not remote_ok:
            st.error(f"Karar verildi ancak kuyruk okunamadı: {remote_path}. İşlem tamamlanmadı.")
            return False, approvals, approvals_sha
        if remote_path.endswith("manual_drafts.json"):
            data = [x for x in (data if isinstance(data, list) else []) if x.get("id") != draft_id]
        elif remote_path.endswith("content_drafts.json"):
            data = data if isinstance(data, dict) else {"drafts": []}
            data["drafts"] = [x for x in data.get("drafts", []) if x.get("id") != draft_id]
            data["draft_count"] = len(data["drafts"])
        else:
            data = data if isinstance(data, dict) else {"designs": []}
            data["designs"] = [x for x in data.get("designs", []) if x.get("id") != draft_id]
            data["design_count"] = len(data["designs"])
        if token:
            raw = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
            ok, _ = github_write_bytes(remote_path, raw, f"Remove resolved Daily Scope draft {draft_id}", sha)
            if not ok:
                return False, approvals, approvals_sha
        else:
            local_path = DATA / remote_path.rsplit("/", 1)[-1]
            write_json(local_path, data)

    # Keep no decision history: the active queue itself is the source of truth.
    approvals = []
    _, new_sha = save_approvals(approvals, approvals_sha)
    return True, approvals, new_sha


def render_office():
    office_html = r"""
<div id="ds-office" style="height:650px;width:100%;border:1px solid #28496d;border-radius:20px;overflow:hidden;position:relative;background:#09182a">
 <div style="position:absolute;z-index:3;left:18px;top:15px;color:#dcecff;font:700 13px Arial;letter-spacing:2px">DAILY SCOPE · INTELLIGENCE STUDIO</div>
 <div id="ds-hint" style="position:absolute;z-index:3;right:18px;top:15px;color:#dcecff;background:#102a47cc;padding:9px 12px;border:1px solid #426384;border-radius:10px;font:12px Arial">Bir ekibin masasına tıkla · Sürükle: döndür · Tekerlek: yakınlaştır</div>
 <div style="position:absolute;z-index:3;left:18px;bottom:16px;color:#bfd4ec;background:#102a47cc;padding:8px 12px;border-radius:9px;font:11px Arial">7 AI AGENT · OPERATIONS FLOOR · COLLABORATION HUB</div>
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
 // Premium autonomous-agent android: machined shell, dark glass visor and cyan status lights
 const shell=mat('#d8e2eb',.28,.72), graphite=mat('#26384b',.32,.72);
 const accent=new THREE.MeshStandardMaterial({color,roughness:.24,metalness:.55,emissive:color,emissiveIntensity:.32});
 const glow=new THREE.MeshStandardMaterial({color:'#7ee7ff',roughness:.18,metalness:.25,emissive:'#24bce8',emissiveIntensity:1.6});
 const visor=new THREE.MeshPhysicalMaterial({color:'#071a2b',roughness:.12,metalness:.55,clearcoat:1,clearcoatRoughness:.08});
 const joint=mat('#536a7e',.3,.8), zz=z+.82;
 const sphere=(r,m,px,py,pz,sx=1,sy=1,sz=1)=>{const o=new THREE.Mesh(new THREE.SphereGeometry(r,24,18),m);o.position.set(px,py,pz);o.scale.set(sx,sy,sz);o.castShadow=true;scene.add(o);return o;};
 const limb=(a,b,r1,r2,m)=>{const A=new THREE.Vector3(...a),B=new THREE.Vector3(...b),v=B.clone().sub(A);const o=new THREE.Mesh(new THREE.CylinderGeometry(r2,r1,v.length(),16),m);o.position.copy(A.add(B).multiplyScalar(.5));o.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),v.normalize());o.castShadow=true;scene.add(o);return o;};
 for(const side of [-1,1]){
   const sx=x+side*.14;
   limb([sx,.62,zz],[sx,.28,zz+.02],.095,.075,graphite);
   sphere(.105,joint,sx,.62,zz);
   box(.25,.12,.39,graphite,sx,.12,zz+.08);
 }
 const torso=new THREE.Mesh(new THREE.CapsuleGeometry(.22,.34,6,14),shell);torso.position.set(x,.99,zz);torso.castShadow=true;scene.add(torso);
 box(.25,.20,.045,graphite,x,.98,zz+.215);
 sphere(.065,glow,x,.99,zz+.25,.9,1,.38);
 for(const side of [-1,1]){
   sphere(.13,shell,x+side*.27,1.19,zz);
   limb([x+side*.29,1.16,zz],[x+side*.38,.91,zz+.02],.075,.065,graphite);
   sphere(.075,joint,x+side*.38,.91,zz+.02);
   limb([x+side*.38,.91,zz+.02],[x+side*.30,.77,zz+.12],.06,.045,shell);
   sphere(.065,graphite,x+side*.30,.75,zz+.12);
 }
 sphere(.205,shell,x,1.48,zz,1,1.08,.92);
 box(.29,.105,.045,visor,x,1.49,zz+.177);
 sphere(.025,glow,x-.075,1.49,zz+.205);
 sphere(.025,glow,x+.075,1.49,zz+.205);
 limb([x,1.68,zz],[x,1.78,zz],.018,.012,graphite);
 sphere(.027,accent,x,1.80,zz);
 box(.12,.055,.025,accent,x,.91,zz+.245);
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
manual_drafts, _, manual_drafts_remote = github_read_json("virtual_office/data/manual_drafts.json", [])
approvals, approvals_sha, approvals_remote = load_approvals()
# Merge by ID; generated PNG drafts take precedence over older inline SVG drafts.
_draft_map = {}
for _draft in (manual_drafts if isinstance(manual_drafts, list) else []) + content_data.get("drafts", []):
    _draft_map[_draft.get("id") or _draft.get("title")] = _draft
drafts = list(_draft_map.values())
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
st.caption("Otomatik saatlik paylaşım kapalı · İçerik yalnızca talep edildiğinde hazırlanır · Yayın öncesi açık onayın gerekir.")

tab_names = ["🏢 Ofis", "📡 Radar", "🔎 Search", "🛡️ Controller", "🎨 Designer", "✍️ Content", "📥 Onay Merkezi", "📊 Reporting"]
tabs = st.tabs(tab_names)

with tabs[0]:
    st.subheader("Sanal merkez")
    st.caption("Premium 3D operasyon merkezi · Ajan istasyonlarını seçebilir, sürükleyerek görünümü döndürebilir ve tekerlekle yakınlaşabilirsin.")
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

with tabs[4]:
    st.subheader("Designer · Görsel stüdyosu")
    pending_ids = {x.get("id") for x in pending}
    designs=[x for x in design_data.get("designs",[]) if x.get("id") in pending_ids]
    if designs:
        for design in designs:
            png=DATA / design.get("image_file_png","")
            svg=DATA / design.get("image_file","")
            with st.expander(design.get("title","Görsel taslağı")):
                if png.is_file():
                    image_bytes = png.read_bytes()
                    st.image(image_bytes, caption="Küçük önizleme · 1080 × 1350", width=220)
                    with st.expander("Görseli büyüt"):
                        st.image(image_bytes, caption="Designer tarafından oluşturulan tam boy görsel", use_container_width=True)
                    st.download_button("PNG indir",image_bytes,file_name=png.name,mime="image/png",key=f"designer_png_{design.get('id')}")
                elif svg.is_file():
                    st.code(svg.read_text(encoding="utf-8"),language="xml")
                else: st.warning("Görsel dosyası bulunamadı.")
                if design.get("product_url"): st.markdown(f"[Ürün sayfası]({design['product_url']})")
    else:
        st.info("Ajanların doğruladığı ürünler otomatik olarak burada tasarıma dönüşür. Manuel ürün girişi kullanılmaz.")
    st.caption(design_data.get("limitations",""))

with tabs[5]:
    st.subheader("Content Studio · Caption & hashtag")
    if pending:
        for draft in pending:
            with st.expander(f"{draft.get('title','İçerik taslağı')} · Onay bekliyor"):
                st.text_area("Paylaşım açıklaması",draft.get("caption",""),height=190,key=f"caption_{draft.get('id')}")
                st.download_button("Caption TXT indir",draft.get("caption","").encode("utf-8"),file_name=f"{draft.get('id','daily_scope')}_caption.txt",mime="text/plain",key=f"caption_dl_{draft.get('id')}")
                image_path=DATA / draft.get("image_file_png","")
                if image_path.is_file():
                    image_bytes = image_path.read_bytes()
                    st.image(approval_preview(image_bytes, draft),caption="1080 × 1350 paylaşım görseli",use_container_width=True)
                    st.download_button("PNG indir",image_bytes,file_name=image_path.name,mime="image/png",key=f"content_png_{draft.get('id')}")
                elif draft.get("image_base64"):
                    image_bytes = base64.b64decode(draft["image_base64"])
                    st.image(image_bytes,caption="Hazır görsel taslağı",use_container_width=True)
                    st.download_button("PNG indir",image_bytes,file_name=f"{draft.get('id','daily_scope')}.png",mime="image/png",key=f"content_png_{draft.get('id')}")
                elif draft.get("image_svg"):
                    st.markdown(draft["image_svg"],unsafe_allow_html=True)
                else:
                    st.caption("Görsel dosyası bu taslağa henüz eklenmedi.")
                st.caption(draft.get("note",""))
    else:
        st.info("Onay bekleyen içerik yok.")

with tabs[6]:
    st.markdown('<div class="ds-kicker">DAILY SCOPE / CONTENT REVIEW</div>', unsafe_allow_html=True)
    st.title("Paylaşım Onay Merkezi")
    st.caption("Sadece kararını bekleyen içerikler burada görünür. Onay veya red sonrasında taslak kuyruktan kaldırılır.")
    metric_col, info_col = st.columns([1,3])
    with metric_col:
        st.metric("Bekleyen paylaşım", len(pending))
    with info_col:
        st.info("Onay vermek taslağı Instagram'da yayınlamaz. Bu ekranda yalnızca onay kuyruğundan çıkarır; yayınlama işlemi ayrıca yapılır.")
    if pending:
        for draft in pending:
            did = draft.get("id")
            with st.container(border=True):
                left, right = st.columns([1.02, 1], gap="large")
                with left:
                    st.markdown('<div class="ds-kicker">GÖRSEL ÖNİZLEME · 4:5</div>', unsafe_allow_html=True)
                    if draft.get("image_base64"):
                        image_bytes = base64.b64decode(draft["image_base64"])
                        st.image(image_bytes, use_container_width=True)
                    elif draft.get("image_svg"):
                        components.html(
                            '<div style="width:100%;background:#f8e8ee;border-radius:18px;overflow:hidden;padding:8px;">'
                            + draft["image_svg"] +
                            '</div><style>svg{display:block;width:100%;height:auto;max-width:100%;}</style>',
                            height=790, scrolling=False
                        )
                    else:
                        preview_path = DATA / draft.get("image_file_png", "")
                        if preview_path.is_file():
                            st.image(approval_preview(preview_path.read_bytes(), draft), use_container_width=True)
                        else:
                            st.warning("Bu taslağa ait görsel dosyası bulunamadı.")
                with right:
                    st.markdown('<div class="ds-kicker">ONAY BEKLEYEN TASLAK</div>', unsafe_allow_html=True)
                    st.subheader(draft.get("title", "Ürün paylaşımı"))
                    st.caption(f"Referans: {did}")
                    if draft.get("brand") or draft.get("variant"):
                        st.markdown(f"**{draft.get('brand','')}**  ·  {draft.get('variant','')}")
                    if draft.get("prices"):
                        st.markdown("#### Fiyat özeti")
                        for price in draft.get("prices", []):
                            price_value = money(price.get("price_try"))
                            condition = price.get("condition", "")
                            store = price.get("store", "Mağaza")
                            st.markdown(
                                f'<div class="ds-price-row">'
                                f'<span class="ds-price-store">{store}<small class="ds-price-condition">{condition}</small></span>'
                                f'<strong class="ds-price-value">{price_value} TL</strong></div>',
                                unsafe_allow_html=True
                            )
                    st.markdown("#### Paylaşım açıklaması")
                    st.text_area("Caption", draft.get("caption", ""), height=245, key=f"approval_caption_{did}", label_visibility="collapsed")
                    if draft.get("product_url"):
                        st.markdown(f"[Ürün detay sayfasını aç ↗]({draft['product_url']})")
                    if draft.get("sources"):
                        with st.expander("Kaynak bağlantıları"):
                            for source in draft["sources"]:
                                st.markdown(f"- [{source.get('name','Kaynak')}]({source.get('url','#')})")
                st.divider()
                left_btn, right_btn, spacer = st.columns([1,1,2])
                if left_btn.button("✓  Onayla", key=f"approve_{did}", type="primary", use_container_width=True):
                    ok, approvals, approvals_sha = remove_resolved_draft(did, approvals, approvals_sha)
                    if ok:
                        st.success("Onaylandı ve bekleyenler listesinden kaldırıldı. Henüz yayınlanmadı.")
                        st.rerun()
                if right_btn.button("✕  Reddet", key=f"reject_{did}", use_container_width=True):
                    ok, approvals, approvals_sha = remove_resolved_draft(did, approvals, approvals_sha)
                    if ok:
                        st.success("Reddedildi ve bekleyenler listesinden kaldırıldı.")
                        st.rerun()
    else:
        st.markdown(
            '<div style="padding:42px 28px;text-align:center;border:1px dashed #45698a;border-radius:20px;background:#122a45;">'
            '<div style="font-size:42px;color:#8bc7ff;">✦</div><h3 style="margin:8px 0;color:#f4f8ff;">Şimdilik bekleyen paylaşım yok</h3>'
            '<p style="color:#c0d0e0;">Yeni ürün keşifleri onay için burada görünecek.</p></div>',
            unsafe_allow_html=True
        )
    if not github_token():
        st.warning("Kalıcı kuyruk işlemleri için Streamlit Secrets içinde yazma yetkili GITHUB_TOKEN tanımlı olmalı.")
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
st.caption("Daily Scope · Ajanlar araştırır, doğrular ve hazırlar. İnsan onayı olmadan yayın yapılmaz; yayın entegrasyonu etkin değilse paylaşım kuyruğunda bekler.")
