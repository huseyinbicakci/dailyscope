import io, json, os, uuid, zipfile
from json_repair import repair_json
from datetime import datetime, timezone
import requests
import streamlit as st
from PIL import Image, ImageDraw, ImageFont

BUCKET = "ds-social-media"
TABLE = "ds_content_queue"
MODEL = "@cf/meta/llama-3.1-8b-fast-v2"

def secret(name):
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.getenv(name, "")).strip()

def make_slide(slide, n, category):
    im = Image.new("RGB", (1080, 1350), (8, 13, 27))
    d = ImageDraw.Draw(im)
    def font(size, bold=False):
        path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        try: return ImageFont.truetype(path, size)
        except Exception: return ImageFont.load_default()
    def wrap(text, fnt, width):
        words, lines, current = str(text or "").split(), [], ""
        for word in words:
            candidate = (current + " " + word).strip()
            if d.textbbox((0,0), candidate, font=fnt)[2] <= width: current = candidate
            else:
                if current: lines.append(current)
                current = word
        if current: lines.append(current)
        return lines
    d.rounded_rectangle((34,34,1046,1316), radius=38, outline=(42,83,145), width=3)
    d.text((78,76), "DAILY SCOPE", font=font(32,True), fill=(123,176,255))
    d.text((80,132), str(category).upper()+"  /  "+str(n).zfill(2)+" — 05", font=font(20,True), fill=(151,171,201))
    d.rounded_rectangle((76,220,1004,1090), radius=28, fill=(16,29,51))
    y=292
    for line in wrap(str(slide.get("title","")).upper(),font(52,True),820)[:5]:
        d.text((126,y),line,font=font(52,True),fill=(247,249,253)); y+=75
    d.rounded_rectangle((126,y+20,250,y+30),radius=5,fill=(82,151,255))
    y+=90
    for line in wrap(slide.get("text",""),font(34),820)[:9]:
        d.text((126,y),line,font=font(34),fill=(211,223,241)); y+=60
    d.text((80,1160),"SEE THE BIGGER PICTURE.",font=font(27,True),fill=(123,176,255))
    d.text((80,1210),"@dailyscope.world",font=font(23),fill=(164,184,213))
    d.text((900,1210),str(n)+"/5",font=font(23,True),fill=(164,184,213))
    out=io.BytesIO(); im.save(out,"JPEG",quality=94,optimize=True); return out.getvalue()

def ai_draft(article):
    token, account = secret("CLOUDFLARE_API_TOKEN"), secret("CLOUDFLARE_ACCOUNT_ID")
    if not token or not account:
        raise RuntimeError("Streamlit Secrets içine CLOUDFLARE_API_TOKEN ve CLOUDFLARE_ACCOUNT_ID eklenmeli.")
    endpoint="https://api.cloudflare.com/client/v4/accounts/"+account+"/ai/run/"+MODEL
    prompt=("Create an English five-slide Instagram news carousel. Use ONLY facts in source; invent no facts, figures, quotes or context. "
      "Slide 1 hook, slides 2-4 verified details, slide 5 cautious takeaway. Each slide title concise, text 25-45 words. "
      "Return JSON only: "+'{"headline":"...","caption":"...","slides":[{"title":"...","text":"..."}],"editor_note":"..."}'
      +". Exactly five slides. Source: "+str(article.get("source",""))+". Category: "+str(article.get("category","WORLD"))
      +". Headline: "+str(article.get("title",""))+". Date: "+str(article.get("published_at",""))
      +". URL: "+str(article.get("url",""))+". Source summary: "+str(article.get("summary","")))
    r=requests.post(endpoint,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
      json={"messages":[{"role":"system","content":"Strict fact-checking news editor. Return valid JSON only."},{"role":"user","content":prompt}],
      "max_tokens":1800,"temperature":0.2},timeout=120)
    r.raise_for_status()
    result=r.json().get("result") or {}
    raw=result.get("response") or ""
    if not raw and result.get("choices"): raw=result["choices"][0].get("message",{}).get("content","")
    raw=str(raw).strip()
    a,b=raw.find("{"),raw.rfind("}")
    if a<0 or b<=a: raise RuntimeError("AI JSON yanıtı okunamadı: "+raw[:400])
    candidate=raw[a:b+1]
    try:
        draft=json.loads(candidate)
    except json.JSONDecodeError:
        # Repair common almost-JSON output from the language model.
        draft=repair_json(candidate, return_objects=True)
    if not isinstance(draft,dict):
        raise RuntimeError("AI yanıtı JSON nesnesine dönüştürülemedi: "+raw[:500])
    if not isinstance(draft.get("slides"),list) or len(draft["slides"])!=5: raise RuntimeError("AI tam olarak 5 slayt üretmedi.")
    for slide in draft["slides"]:
        if not slide.get("title") or not slide.get("text"): raise RuntimeError("Eksik slayt metni.")
    draft["headline"]=draft.get("headline") or article.get("title","")
    draft["caption"]=draft.get("caption") or ""
    draft["editor_note"]=draft.get("editor_note") or ""
    return draft

def save_draft(db, article, draft):
    item_id=str(uuid.uuid4()); urls=[]
    try: db.storage.create_bucket(BUCKET,options={"public":True})
    except Exception: pass
    for n,slide in enumerate(draft["slides"],1):
        path="approval_queue/"+item_id+"/slide_"+str(n).zfill(2)+".jpg"
        db.storage.from_(BUCKET).upload(path,make_slide(slide,n,article.get("category","WORLD")),
          file_options={"content-type":"image/jpeg","upsert":"true"})
        public=db.storage.from_(BUCKET).get_public_url(path)
        if isinstance(public,dict): public=public.get("publicUrl") or public.get("publicURL") or public.get("public_url")
        if not public: raise RuntimeError("Görsel URL'si oluşturulamadı.")
        urls.append(str(public))
    row={"id":item_id,"headline":draft["headline"],"category":article.get("category","WORLD"),
      "source_name":article.get("source",""),"source_url":article.get("url",""),
      "source_summary":article.get("summary",""),"caption":draft["caption"],"slides":draft["slides"],
      "image_urls":urls,"editor_note":draft["editor_note"],"status":"PENDING_APPROVAL",
      "ai_model":MODEL,"created_at":datetime.now(timezone.utc).isoformat()}
    db.table(TABLE).insert(row).execute()
    return item_id

def zip_pack(row):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("caption.txt",row.get("caption",""))
        z.writestr("source.txt",str(row.get("source_name",""))+"\n"+str(row.get("source_url","")))
        for n,url in enumerate(row.get("image_urls") or [],1):
            r=requests.get(url,timeout=45); r.raise_for_status(); z.writestr("slide_"+str(n).zfill(2)+".jpg",r.content)
    out.seek(0); return out.getvalue()

def render_content_studio(db, news):
    st.subheader("İçerik Stüdyosu")
    st.caption("Haber seç → AI taslak ve 5 görsel üretir → sen inceler ve onaylarsın. Otomatik yayınlama kapalıdır.")
    if db is None: st.error("Supabase bağlantısı yok."); return
    if not news: st.info("Önce haberleri yenile."); return
    with st.expander("Yeni içerik hazırla",expanded=True):
        candidates=news[:40]
        ix=st.selectbox("Kaynak haber",range(len(candidates)),format_func=lambda i:str(candidates[i].get("category",""))+" · "+str(candidates[i].get("source",""))+" · "+str(candidates[i].get("title","")))
        article=candidates[ix]
        st.write(article.get("summary","")[:700])
        st.markdown("[Orijinal haberi aç ↗]("+str(article.get("url",""))+")")
        if st.button("✦ AI ile 5 slaytlı taslak oluştur",type="primary"):
            try:
                with st.spinner("İçerik ve görseller hazırlanıyor..."):
                    draft=ai_draft(article); item_id=save_draft(db,article,draft)
                st.success("Taslak onay kuyruğuna eklendi: "+item_id); st.rerun()
            except Exception as e: st.error("Taslak üretilemedi: "+type(e).__name__+": "+str(e))
    st.divider()
    tabs=st.tabs(["Onay bekleyenler","Onaylananlar","Reddedilenler"])
    for tab,status in zip(tabs,["PENDING_APPROVAL","APPROVED","REJECTED"]):
        with tab:
            try: rows=db.table(TABLE).select("*").eq("status",status).order("created_at",desc=True).limit(30).execute().data or []
            except Exception as e: st.error("Kuyruk okunamadı: "+str(e)+". Supabase SQL kurulumunu yap."); rows=[]
            if not rows: st.info("Bu bölümde içerik yok.")
            for row in rows:
                with st.container(border=True):
                    st.markdown("**"+str(row.get("headline","Başlıksız"))+"**")
                    st.caption(str(row.get("category",""))+" · "+str(row.get("source_name","")))
                    if row.get("source_url"): st.markdown("[Kaynak haberi aç ↗]("+row["source_url"]+")")
                    urls=row.get("image_urls") or []
                    cols=st.columns(min(3,len(urls))) if urls else []
                    for i,url in enumerate(urls): cols[i%len(cols)].image(url,caption="Slayt "+str(i+1),use_container_width=True)
                    st.text_area("Instagram açıklaması",row.get("caption",""),height=130,disabled=True,key="cap_"+row["id"])
                    if status=="PENDING_APPROVAL":
                        note=st.text_input("Editör notu",key="note_"+row["id"])
                        left,right=st.columns(2)
                        if left.button("✓ Onayla",key="yes_"+row["id"],use_container_width=True):
                            try:
                                db.table(TABLE).update({"status":"APPROVED","human_approval":True,"approved_at":datetime.now(timezone.utc).isoformat(),"editor_note":note or row.get("editor_note","")}).eq("id",row["id"]).eq("status","PENDING_APPROVAL").execute()
                                st.success("İçerik senin onayınla onaylandı."); st.rerun()
                            except Exception as e: st.error("Onay kaydedilemedi: "+str(e))
                        if right.button("✕ Reddet",key="no_"+row["id"],use_container_width=True):
                            try:
                                db.table(TABLE).update({"status":"REJECTED","human_approval":False,"rejected_at":datetime.now(timezone.utc).isoformat(),"editor_note":note or row.get("editor_note","")}).eq("id",row["id"]).eq("status","PENDING_APPROVAL").execute()
                                st.rerun()
                            except Exception as e: st.error("Ret kaydedilemedi: "+str(e))
                    else: st.caption("Durum: "+status)
                    try:
                        st.download_button("⬇️ Görseller + açıklama paketini indir",data=zip_pack(row),file_name="DailyScope_"+row["id"][:8]+".zip",mime="application/zip",key="zip_"+row["id"],use_container_width=True)
                    except Exception as e: st.warning("Paket indirilemedi: "+str(e))
    st.info("Bu sürüm Instagram'a otomatik gönderi atmaz. Onaylanan paket, Instagram'da senin paylaşman için hazır tutulur.")
