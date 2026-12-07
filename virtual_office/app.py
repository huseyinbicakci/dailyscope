import json
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).parent
DATA = ROOT / "data"
AGENTS_FILE = DATA / "agents.json"
APPROVALS_FILE = DATA / "approvals.json"
RADAR_FILE = DATA / "radar_results.json"

st.set_page_config(page_title="Daily Scope | Virtual Office", page_icon="🔷", layout="wide")

st.markdown("""
<style>
.stApp { background: linear-gradient(135deg,#f3f7fc 0%,#e3ebf6 55%,#d3deed 100%); }
.block-container { padding-top: 1.5rem; max-width: 1500px; }
h1,h2,h3,p,div { color: #172b4d; }
[data-testid="stMetric"] { background:rgba(255,255,255,.78); padding:14px; border-radius:16px; border:1px solid #cbd8e8; }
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

st.title("🔷 Daily Scope — Virtual Office")
st.caption("AI ekip merkezi · Araştırma, doğrulama, tasarım ve yayın onayı")
m1,m2,m3 = st.columns(3)
m1.metric("Ajan", len(agents))
m2.metric("Onay bekleyen içerik", len([x for x in approvals if x.get("status") == "pending"]))
m3.metric("Yayın modu", "Manuel onay")

st.subheader("Radar · Türkiye'de alışveriş sinyalleri")
if radar.get("status") == "ok":
    st.caption(f"Son kontrol (UTC): {radar.get('checked_at_utc', '—')} · Kaynak: Google Trends Türkiye")
    signals = radar.get("shopping_signals", [])
    if signals:
        st.dataframe([{
            "Arama": item.get("query", ""),
            "Kategori": ", ".join(item.get("categories", [])),
            "Yaklaşık trafik": item.get("traffic", "—"),
            "Tarih": item.get("published", "")
        } for item in signals], use_container_width=True, hide_index=True)
    else:
        st.info("Son taramada alışveriş anahtar kelimeleriyle eşleşen trend bulunmadı. Bu, kategorilerde talep olmadığı anlamına gelmez.")
else:
    st.info("Radar ilk taramasını bekliyor. GitHub Actions bölümünden 'Daily Scope Virtual Office' iş akışını Run workflow ile başlatabilirsin.")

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
    st.subheader("Yayın onay merkezi")
    if not approvals:
        st.info("Henüz onaya gönderilmiş içerik yok. Ajan iş akışı tamamlandığında taslaklar burada görünecek.")
    for item in approvals:
        st.markdown(f"**{item.get('title','İçerik taslağı')}**")
        st.write(item.get("caption",""))
        if item.get("image"):
            st.image(item["image"], use_container_width=True)
        c1,c2=st.columns(2)
        c1.button("OK · Onayla", key=f"ok_{item.get('id')}", disabled=True, help="Yayın entegrasyonu henüz etkin değil.")
        c2.button("Reddet", key=f"no_{item.get('id')}", disabled=True)

st.caption("Radar şu anda Google Trends Türkiye RSS akışındaki alışverişle ilişkili aramaları sınıflandırır. Bu sinyaller satış verisi değildir; fiyat araştırması ve içerik üretimi sonraki aşamalardır.")
