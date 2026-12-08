import json
import csv
import io
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).parent
DATA = ROOT / "data"
AGENTS_FILE = DATA / "agents.json"
APPROVALS_FILE = DATA / "approvals.json"
RADAR_FILE = DATA / "radar_results.json"
SEARCH_FILE = DATA / "search_results.json"

st.set_page_config(page_title="Daily Scope | Virtual Office", page_icon="🔷", layout="wide")

st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp { background: linear-gradient(145deg,#071426 0%,#0b1d36 55%,#10294a 100%); color:#eef4ff; }
.block-container { padding-top:1.5rem; max-width:1500px; }
html, body, [class*="css"], [data-testid="stMarkdownContainer"] { color:#eaf1ff !important; }
h1,h2,h3,h4,h5,h6,p,li,label,small { color:#eaf1ff !important; }
[data-testid="stCaptionContainer"], .stCaption { color:#b7c8e2 !important; }
[data-testid="stMetric"] { background:#122b4b; border:1px solid #28466d; border-radius:16px; padding:14px; }
[data-testid="stMetricLabel"], [data-testid="stMetricValue"], [data-testid="stMetricDelta"] { color:#f2f6ff !important; }
.stAlert, [data-testid="stAlert"] { background:#142f50 !important; border:1px solid #35577f !important; color:#edf4ff !important; }
.stAlert p, [data-testid="stAlert"] p { color:#edf4ff !important; }
[data-testid="stDataFrame"], [data-testid="stTable"] { background:#102744; border:1px solid #29476c; border-radius:12px; }
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] > div { background:#102744 !important; color:#f4f7ff !important; border-color:#45658d !important; }
.stButton button { background:#1b4778; color:#fff !important; border:1px solid #5478a3; border-radius:10px; }
.stButton button:hover { background:#285b91; border-color:#86a9d2; }
a { color:#8fc5ff !important; }
hr { border-color:#29476c !important; }
</style>
""", unsafe_allow_html=True)

def read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback

agents = read_json(AGENTS_FILE, [])
approvals = read_json(APPROVALS_FILE, [])
radar = read_json(RADAR_FILE, {"status": "waiting", "shopping_signals": []})
search_data = read_json(SEARCH_FILE, {"status": "waiting_for_radar", "candidates": []})

st.title("🔷 Daily Scope — Virtual Office")
st.caption("AI ekip merkezi · Araştırma, doğrulama, tasarım ve yayın onayı")
m1,m2,m3 = st.columns(3)
m1.metric("Ajan", len(agents))
m2.metric("Onay bekleyen içerik", len([x for x in approvals if x.get("status") == "pending"]))
m3.metric("Yayın modu", "Manuel onay")

st.subheader("Radar · Çok kaynaklı Türkiye keşfi")
if radar.get("status") == "ok":
    st.caption(f"Son tarama (UTC): {radar.get('checked_at_utc', '—')} · Başarılı kaynak: {radar.get('source_count_ok', 0)}")
    source_rows = [{"Kaynak": s.get("source"), "Durum": "Başarılı" if s.get("status") == "ok" else "Erişim hatası", "Kayıt": s.get("items", 0)} for s in radar.get("source_status", [])]
    if source_rows:
        with st.expander("Kaynak durumu ve kapsam", expanded=False):
            st.dataframe(source_rows, use_container_width=True, hide_index=True)
    signals = radar.get("shopping_signals", [])
    if signals:
        categories = sorted({cat for item in signals for cat in item.get("categories", [])})
        selected = st.multiselect("Kategori filtresi", categories, default=categories)
        filtered = [item for item in signals if set(item.get("categories", [])) & set(selected)]
        st.caption(f"{len(filtered)} keşif sinyali · Bu liste ürün satış sıralaması değildir.")
        st.dataframe([{
            "Keşif başlığı": item.get("query", ""),
            "Kategori": ", ".join(item.get("categories", [])),
            "Sinyal": "Trend araması" if item.get("signal_type") == "trending_search" else "Haber keşfi",
            "Alışveriş ipucu": "Var" if item.get("buying_intent_hint") else "Yok",
            "Öncelik": item.get("opportunity_score", 0),
            "Tarih": item.get("published", "")
        } for item in filtered], use_container_width=True, hide_index=True)
        st.caption(radar.get("methodology", ""))
    else:
        st.info("Kaynaklar tarandı ancak gösterilecek keşif sinyali bulunamadı. Kaynak durumlarını kontrol edebilirsin.")
else:
    st.warning("Radar kaynaklarına erişilemedi. GitHub Actions çalışma kayıtlarını kontrol et.")
st.caption(radar.get("limitations", "Trend ve haber sinyalleri ürün fiyatı, stok veya satış hacmi doğrulaması değildir."))

st.subheader("Search · Ürün araştırma kuyruğu")
if search_data.get("status") == "ok":
    st.caption(f"Son hazırlama (UTC): {search_data.get('checked_at_utc', '—')} · Aday: {search_data.get('candidate_count', 0)}")
    for i, item in enumerate(search_data.get("candidates", []), start=1):
        with st.expander(f"{i}. {item.get('query', 'Ürün adayı')} · {', '.join(item.get('categories', []))}"):
            st.write(f"Keşif kaynağı: {item.get('discovery_source', '—')}")
            st.write(item.get("verification_status", "Doğrulama bekliyor"))
            if item.get("discovery_url"):
                st.markdown(f"[Keşif kaynağını aç]({item['discovery_url']})")
            st.markdown("**Mağazalarda ara**")
            for retailer in item.get("retailer_searches", []):
                st.markdown(f"- [{retailer['retailer']}]({retailer['url']})")
else:
    st.info("Search ajanı ilk ürün araştırma kuyruğunu hazırlıyor. GitHub Actions iş akışını yeniden çalıştır.")
st.caption(search_data.get("limitations", "Mağaza arama bağlantıları fiyat veya stok doğrulaması anlamına gelmez."))


st.subheader("Controller · Otomatik ürün kontrolü")
controller_data = read_json(DATA / "controller_results.json", {"status":"waiting", "tasks":[]})
tasks = controller_data.get("tasks", [])
verified_tasks = [t for t in tasks if t.get("status") == "verified"]
needs_check = [t for t in tasks if t.get("status") != "verified"]
k1,k2,k3 = st.columns(3)
k1.metric("Kontrol edilen aday", len(tasks))
k2.metric("Yapılandırılmış veriden doğrulanan", len(verified_tasks))
k3.metric("Manuel kontrol gereken", len(needs_check))
if tasks:
    for task in tasks:
        label = "Doğrulandı" if task.get("status") == "verified" else "Manuel kontrol gerekli"
        with st.expander(f"{task.get('id')} · {task.get('query','Ürün adayı')} · {label}"):
            v = task.get("verification", {})
            if task.get("status") == "verified":
                st.write(f"**Ürün:** {v.get('product_name')}")
                st.write(f"**Varyant:** {v.get('variant')} · **Satıcı:** {v.get('seller')}")
                st.write(f"**Fiyat:** {v.get('price_try')} TL · **Stok:** {v.get('availability')}")
                st.markdown(f"[Ürün sayfasını aç]({v.get('product_url')})")
            else:
                st.caption(v.get("evidence_note", "Yeterli ürün verisi bulunamadı."))
            for check in task.get("automated_checks", []):
                st.write(f"{check.get('retailer')}: {check.get('fetch_status')} · Yapılandırılmış ürün: {check.get('products_found',0)}")
            for retailer in task.get("retailer_searches", []):
                st.markdown(f"- [{retailer.get('retailer')}]({retailer.get('url')})")
else:
    st.info("Controller henüz ürün adayı almadı.")
st.caption(controller_data.get("limitations", ""))

template_path = DATA / "manual_verification_template.csv"
if template_path.exists():
    st.download_button("Manuel doğrulama şablonunu indir (CSV)", template_path.read_bytes(), file_name="daily_scope_manual_verification.csv", mime="text/csv")
uploaded_checks = st.file_uploader("Doldurulmuş doğrulama CSV dosyasını yükle", type=["csv"], key="manual_verification_upload")
if uploaded_checks is not None:
    try:
        rows = list(csv.DictReader(io.StringIO(uploaded_checks.getvalue().decode("utf-8-sig"))))
        valid_rows = []
        for row in rows:
            required = ["product_url","product_name","variant","seller","price_try","availability","checked_at_utc"]
            if all((row.get(k) or "").strip() for k in required) and row["availability"].strip().lower() == "in_stock":
                try:
                    float(row["price_try"].replace(",", "."))
                    valid_rows.append(row)
                except ValueError:
                    pass
        st.caption(f"{len(valid_rows)} eksiksiz ve stokta olarak işaretlenmiş satır bulundu. Bu önizleme yalnızca mevcut oturumda geçerlidir.")
        for row in valid_rows:
            st.markdown(f"**{row['product_name']}** · {row['variant']}")
            st.write(f"{row['price_try']} TL · {row['seller']}")
            st.markdown(f"[Ürün sayfası]({row['product_url']})")
            st.caption("CSV'deki bilgiler kullanıcı tarafından girilmiştir; bağımsız otomatik doğrulama değildir.")
    except Exception:
        st.error("CSV okunamadı. UTF-8 CSV şablonunu kullanarak yeniden yükle.")

st.subheader("Designer · 4:5 ürün görselleri")
design_data = read_json(DATA / "design_results.json", {"designs":[]})
designs = {d.get("id"): d for d in design_data.get("designs", [])}
if designs:
    for design in design_data.get("designs", []):
        image_path = DATA / design.get("image_file", "")
        if image_path.exists():
            with st.expander(design.get("title", "Görsel taslağı")):
                svg_content = image_path.read_text(encoding="utf-8")
                components.html(svg_content, height=540, scrolling=True)
                st.download_button(
                    "Görseli indir (SVG)",
                    data=svg_content.encode("utf-8"),
                    file_name=image_path.name,
                    mime="image/svg+xml",
                    key=f"download_design_{design.get('id')}"
                )
                st.caption("Görsel taslağı — henüz yayınlanmadı.")
else:
    st.info("Görsel tasarımı, Controller doğrulamasından geçen ürünler için otomatik hazırlanır.")
st.caption(design_data.get("limitations", "Doğrulanmamış ürünler için görsel üretilmez."))

st.subheader("Content Studio · Paylaşım taslakları")
content_data = read_json(DATA / "content_drafts.json", {"drafts":[]})
drafts = content_data.get("drafts", [])
if drafts:
    for draft in drafts:
        with st.expander(draft.get("title", "İçerik taslağı")):
            caption_text = draft.get("caption", "")
            st.text(caption_text)
            st.download_button(
                "Açıklamayı indir",
                data=caption_text.encode("utf-8"),
                file_name=f"{draft.get('id', 'daily-scope')}_caption.txt",
                mime="text/plain",
                key=f"download_caption_{draft.get('id')}"
            )
            image_path = DATA / draft.get("image_file", "")
            if draft.get("image_file") and image_path.exists():
                svg_content = image_path.read_text(encoding="utf-8")
                components.html(svg_content, height=540, scrolling=True)
                st.download_button(
                    "Paylaşım görselini indir (SVG)",
                    data=svg_content.encode("utf-8"),
                    file_name=image_path.name,
                    mime="image/svg+xml",
                    key=f"download_post_{draft.get('id')}"
                )
            st.caption(draft.get("note", ""))
else:
    st.info("Henüz tüm alanları doğrulanmış ve stokta görünen ürün yok. Bu nedenle paylaşım taslağı oluşturulmadı.")
st.caption(content_data.get("limitations", ""))

st.subheader("Reporting · Günlük rapor")
report_path = DATA / "daily_scope_report.csv"
if report_path.exists():
    st.download_button("Günlük raporu indir (CSV)", report_path.read_bytes(), file_name="daily_scope_report.csv", mime="text/csv")
else:
    st.info("İlk zamanlanmış çalışmada rapor dosyası üretilecek.")

st.subheader("Sanal ofis")
office_html = r"""
<div id="office" style="height:480px;border-radius:22px;overflow:hidden;background:radial-gradient(circle at 50% 35%,#f5f8fd,#b9cbe2 78%);position:relative">
<div style="position:absolute;z-index:2;left:18px;top:14px;color:#203b63;font:600 13px Arial">DAILYSCOPE · AGENT FLOOR</div>
<div id="hint" style="position:absolute;z-index:2;right:18px;top:14px;color:#48658a;font:12px Arial">3D çalışma alanı · Masalara tıkla</div>
<script type="module">
import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js';
const host=document.getElementById('office');
const scene=new THREE.Scene(); scene.background=new THREE.Color('#dce6f2');
scene.fog=new THREE.Fog('#dce6f2',18,36);
const camera=new THREE.PerspectiveCamera(42,host.clientWidth/host.clientHeight,.1,100);
camera.position.set(10,10,14); camera.lookAt(0,0,0);
const renderer=new THREE.WebGLRenderer({antialias:true}); renderer.setPixelRatio(Math.min(devicePixelRatio,2)); renderer.setSize(host.clientWidth,host.clientHeight); renderer.shadowMap.enabled=true; host.appendChild(renderer.domElement);
scene.add(new THREE.HemisphereLight(0xffffff,0x7189aa,2));
const light=new THREE.DirectionalLight(0xffffff,2.2); light.position.set(5,10,7); light.castShadow=true; scene.add(light);
const floor=new THREE.Mesh(new THREE.BoxGeometry(15,.25,10),new THREE.MeshStandardMaterial({color:'#c5d3e5',roughness:.8})); floor.position.y=-.2; floor.receiveShadow=true; scene.add(floor);
const mat=(color,roughness=.55)=>new THREE.MeshStandardMaterial({color,roughness});
const names=['RADAR','SEARCH','CONTROL','DESIGN','TEXT','MANAGER','REPORT'];
const colors=['#4f78a8','#587fae','#365d8c','#7397c0','#456b9b','#263f67','#668bb5'];
const desks=[];
names.forEach((name,i)=>{
 const x=(i%4)*3.4-5.1, z=Math.floor(i/4)*3.2-1.4;
 const desk=new THREE.Mesh(new THREE.BoxGeometry(2.35,.22,1.35),mat('#f4f7fb')); desk.position.set(x,.65,z); desk.castShadow=true; scene.add(desk);
 const legmat=mat('#526b8c'); [[-1,-.45],[-1,.45],[1,-.45],[1,.45]].forEach(([a,b])=>{const leg=new THREE.Mesh(new THREE.BoxGeometry(.09,.75,.09),legmat);leg.position.set(x+a,.22,z+b);scene.add(leg)});
 const screen=new THREE.Mesh(new THREE.BoxGeometry(.95,.62,.08),mat(colors[i]));screen.position.set(x,.99,z-.35);screen.rotation.x=-.15;scene.add(screen);
 const glow=new THREE.Mesh(new THREE.BoxGeometry(.72,.38,.025),mat('#e5edf7'));glow.position.set(x,.99,z-.295);glow.rotation.x=-.15;scene.add(glow);
 const chair=new THREE.Mesh(new THREE.BoxGeometry(.75,.75,.65),mat('#7892b4'));chair.position.set(x,.42,z+1.05);scene.add(chair);
 const label=document.createElement('div'); label.textContent=name; label.style.cssText='position:absolute;display:none;background:#fff;color:#203b63;padding:6px 10px;border-radius:9px;font:12px Arial;pointer-events:none'; host.appendChild(label);
 desks.push({desk,name});
});
const ray=new THREE.Raycaster(),mouse=new THREE.Vector2();
renderer.domElement.addEventListener('click',e=>{const r=renderer.domElement.getBoundingClientRect();mouse.x=((e.clientX-r.left)/r.width)*2-1;mouse.y=-((e.clientY-r.top)/r.height)*2+1;ray.setFromCamera(mouse,camera);const hit=ray.intersectObjects(desks.map(d=>d.desk));if(hit.length){const d=desks.find(x=>x.desk===hit[0].object);document.getElementById('hint').textContent='Seçilen ekip: '+d.name;}});
let drag=false,lastX=0; renderer.domElement.addEventListener('pointerdown',e=>{drag=true;lastX=e.clientX});window.addEventListener('pointerup',()=>drag=false);window.addEventListener('pointermove',e=>{if(drag){camera.position.applyAxisAngle(new THREE.Vector3(0,1,0),(e.clientX-lastX)*.004);lastX=e.clientX;camera.lookAt(0,0,0)}});
function animate(){requestAnimationFrame(animate);renderer.render(scene,camera)} animate();
new ResizeObserver(()=>{camera.aspect=host.clientWidth/host.clientHeight;camera.updateProjectionMatrix();renderer.setSize(host.clientWidth,host.clientHeight)}).observe(host);
</script></div>
"""
components.html(office_html, height=500, scrolling=False)

left,right = st.columns([1,1])
with left:
    st.subheader("Ajan ekibi")
    for agent in agents:
        st.markdown(f"**{agent['emoji']} {agent['name']}**  ·  {agent['role']}  \n<small>{agent['description']}</small>", unsafe_allow_html=True)
with right:
    st.subheader("Yayın güvenliği")
    st.success("Instagram otomatik yayınlama kapalı.")
    st.write("Bu panel içerik hazırlama ve indirme içindir. Instagram'a otomatik gönderim yapılmaz.")
    st.write("Yayın kararı ve paylaşım, senin manuel kontrolünden sonra Instagram uygulamasında yapılır.")
    st.caption("Onay butonu veya yayın entegrasyonu şu anda etkin değildir; sistem yayınlandı gibi bir durum göstermez.")

st.caption("Radar şu anda Google Trends Türkiye RSS akışındaki alışverişle ilişkili aramaları sınıflandırır. Bu sinyaller satış verisi değildir; fiyat araştırması ve içerik üretimi sonraki aşamalardır.")
