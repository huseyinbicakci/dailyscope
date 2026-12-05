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
        raise RuntimeError("GitHub Actions secrets CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID missing.")
    endpoint = "https://api.cloudflare.com/client/v4/accounts/" + account + "/ai/run/" + MODEL
    source = (
        "SOURCE: " + str(article.get("source", "")) +
        "\nCATEGORY: " + str(article.get("category", "WORLD")) +
        "\nHEADLINE: " + str(article.get("title", "")) +
        "\nDATE: " + str(article.get("published_at", "")) +
        "\nURL: " + str(article.get("url", "")) +
        "\nSOURCE SUMMARY: " + str(article.get("summary", ""))
    )
    system = (
        "You are a strict fact-checking news editor. Output one valid JSON object only. "
        "Never use markdown fences. Never invent facts. The slides array MUST contain exactly "
        "five objects. Each object must have non-empty string fields title and text."
    )
    user_prompt = (
        "Create an English Instagram news carousel based ONLY on the source below. "
        "Return exactly this JSON schema: "
        '{"headline":"string","caption":"string","slides":['
        '{"title":"string","text":"string"},'
        '{"title":"string","text":"string"},'
        '{"title":"string","text":"string"},'
        '{"title":"string","text":"string"},'
        '{"title":"string","text":"string"}],"editor_note":"string"}. '
        "There must be exactly FIVE slide objects, not one and not a summary. "
        "Slide 1: hook. Slides 2-4: distinct verified details. Slide 5: cautious takeaway. "
        "Each slide text should be 25-45 words.\n\n" + source
    )
    last_problem = "no response"
    for attempt in range(1, 4):
        prompt = user_prompt
        if attempt > 1:
            prompt += (
                "\n\nCORRECTION REQUIRED: Your previous answer did not contain exactly five valid slides. "
                "Regenerate the COMPLETE JSON object. Count the five slide objects before responding. "
                "Do not return an explanation or fewer than five slides.\nPrevious output:\n" + raw[:5000]
            )
        response = requests.post(
            endpoint,
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
            json={"messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt}
            ], "max_tokens": 2600, "temperature": 0.1},
            timeout=120
        )
        response.raise_for_status()
        result = response.json().get("result") or {}
        raw = result.get("response") or ""
        if not raw and result.get("choices"):
            raw = result["choices"][0].get("message", {}).get("content", "")
        raw = str(raw).strip()
        a, b = raw.find("{"), raw.rfind("}")
        if a < 0 or b <= a:
            last_problem = "AI response did not contain a JSON object"
            continue
        candidate = raw[a:b+1]
        try:
            draft = json.loads(candidate)
        except json.JSONDecodeError:
            draft = repair_json(candidate, return_objects=True)
        if not isinstance(draft, dict):
            last_problem = "AI response could not be repaired to a JSON object"
            continue
        slides = draft.get("slides")
        if not isinstance(slides, list) or len(slides) != 5:
            last_problem = "AI returned " + str(len(slides) if isinstance(slides, list) else 0) + " slides; expected 5"
            continue
        if any(not isinstance(slide, dict) or not slide.get("title") or not slide.get("text") for slide in slides):
            last_problem = "one or more slides had missing title/text"
            continue
        draft["headline"] = draft.get("headline") or article.get("title", "")
        draft["caption"] = draft.get("caption") or ""
        draft["editor_note"] = draft.get("editor_note") or ""
        return draft
    raise RuntimeError("AI could not produce a valid five-slide carousel after 3 attempts: " + last_problem)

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


def _meta_request(method, url, **kwargs):
    response = requests.request(method, url, timeout=60, **kwargs)
    try:
        payload = response.json()
    except Exception:
        payload = {"raw": response.text[:1000]}
    if response.status_code >= 400 or (isinstance(payload, dict) and payload.get("error")):
        error = payload.get("error", payload) if isinstance(payload, dict) else payload
        raise RuntimeError("Meta Graph API: " + str(error)[:1200])
    return payload


def _wait_for_container(container_id, base, token, max_checks=18):
    import time
    for _ in range(max_checks):
        state = _meta_request(
            "GET", base + "/" + container_id,
            params={"fields": "status_code,status", "access_token": token}
        )
        status = state.get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError("Instagram media preparation failed: " + str(state))
        time.sleep(5)
    raise RuntimeError("Instagram media preparation timed out; nothing was published.")


def publish_instagram_carousel(row):
    token = secret("INSTAGRAM_ACCESS_TOKEN")
    ig_user_id = secret("INSTAGRAM_USER_ID") or "17841411996389216"
    version = secret("META_GRAPH_API_VERSION") or "v25.0"
    if not token:
        raise RuntimeError("Add INSTAGRAM_ACCESS_TOKEN to Streamlit Secrets.")
    urls = row.get("image_urls") or []
    if not isinstance(urls, list) or not 1 <= len(urls) <= 10:
        raise RuntimeError("Instagram post requires 1-10 images.")
    for index, url in enumerate(urls, 1):
        check = requests.get(url, timeout=30, stream=True)
        check.close()
        if check.status_code != 200:
            raise RuntimeError("Slide " + str(index) + " is not publicly reachable (HTTP " + str(check.status_code) + ").")
    base = "https://graph.facebook.com/" + version
    if len(urls) == 1:
        container = _meta_request("POST", base + "/" + ig_user_id + "/media",
            data={"image_url": urls[0], "caption": (row.get("caption") or "")[:2200], "access_token": token})
        creation_id = container.get("id")
        if not creation_id: raise RuntimeError("Could not create Instagram image container.")
        _wait_for_container(creation_id, base, token)
    else:
        children = []
        for url in urls:
            child = _meta_request("POST", base + "/" + ig_user_id + "/media",
                data={"image_url": url, "is_carousel_item": "true", "access_token": token})
            child_id = child.get("id")
            if not child_id: raise RuntimeError("Could not create an Instagram carousel slide container.")
            children.append(child_id)
        for child_id in children: _wait_for_container(child_id, base, token)
        parent = _meta_request("POST", base + "/" + ig_user_id + "/media",
            data={"media_type": "CAROUSEL", "children": ",".join(children),
                  "caption": (row.get("caption") or "")[:2200], "access_token": token})
        creation_id = parent.get("id")
        if not creation_id: raise RuntimeError("Could not create the Instagram carousel container.")
        _wait_for_container(creation_id, base, token)
    published = _meta_request(
        "POST", base + "/" + ig_user_id + "/media_publish",
        data={"creation_id": parent_id, "access_token": token}
    )
    media_id = published.get("id")
    if not media_id:
        raise RuntimeError("Meta did not return a published media ID.")
    details = _meta_request(
        "GET", base + "/" + media_id,
        params={"fields": "id,permalink", "access_token": token}
    )
    return {"id": media_id, "permalink": details.get("permalink", "")}


def make_quote_image(quote, category):
    im = Image.new("RGB", (1080, 1350), (16, 20, 29))
    d = ImageDraw.Draw(im)
    try:
        regular = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 54)
        bold = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
    except Exception:
        regular = bold = small = ImageFont.load_default()
    d.rectangle((44,44,1036,1306), outline=(183,125,96), width=3)
    d.text((92,92), "DAILY SCOPE  /  " + category.upper(), font=bold, fill=(225,177,139))
    words, lines, line = quote.split(), [], ""
    for word in words:
        test = (line + " " + word).strip()
        if d.textbbox((0,0), test, font=regular)[2] <= 850:
            line = test
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    total_h = len(lines) * 78
    y = max(350, (1350-total_h)//2)
    for part in lines:
        d.text((110,y), part, font=regular, fill=(250,247,240))
        y += 78
    d.rounded_rectangle((110,y+28,260,y+38), radius=5, fill=(225,145,105))
    d.text((92,1165), "SEE MORE. FEEL MORE.", font=bold, fill=(225,177,139))
    d.text((92,1215), "@dailyscope.world", font=small, fill=(190,194,202))
    out=io.BytesIO(); im.save(out,"JPEG",quality=94,optimize=True); return out.getvalue()


def save_quote_draft(db, quote, category, caption):
    item_id = str(uuid.uuid4())
    path = "quotes/" + item_id + "/post.jpg"
    try: db.storage.create_bucket(BUCKET, options={"public": True})
    except Exception: pass
    db.storage.from_(BUCKET).upload(path, make_quote_image(quote, category),
        file_options={"content-type":"image/jpeg","upsert":"true"})
    public = db.storage.from_(BUCKET).get_public_url(path)
    if isinstance(public, dict):
        public = public.get("publicUrl") or public.get("publicURL") or public.get("public_url")
    if not public: raise RuntimeError("Quote görseli için public URL alınamadı.")
    row = {
        "id": item_id, "headline": quote[:180], "category": "QUOTE_" + category.upper(),
        "source_name": "Daily Scope Original", "source_url": None,
        "source_summary": quote, "caption": caption,
        "slides": [{"title": category, "text": quote}], "image_urls": [str(public)],
        "editor_note": "Özgün söz; insan editör onayı bekliyor.",
        "status": "PENDING_APPROVAL", "human_approval": False,
        "ai_model": "DailyScope Quote Studio", "created_at": datetime.now(timezone.utc).isoformat()
    }
    db.table(TABLE).insert(row).execute()
    return item_id


def render_content_studio(db, news):
    st.subheader("İçerik Stüdyosu")
    st.caption("Söz / sokak kültürü veya haber içeriği hazırla; önizle ve insan onayına gönder.")
    if db is None: st.error("Supabase bağlantısı yok."); return
    with st.expander("✦ Yeni Daily Scope sözü hazırla", expanded=True):
        quote_categories = ["Duvar yazısı", "Araba arkası", "Rakı masası", "Kahve önü", "Tabela", "Estetik kare"]
        category = st.selectbox("Görsel konsepti", quote_categories, key="quote_category")
        quote = st.text_area("Özgün söz", value="Herkes bir yere yetişiyor da, kendine geç kalan çok.", max_chars=180, key="quote_text")
        quote_caption = st.text_area("Gönderi açıklaması", value="Herkese yetişirken kendini unutma. 🖤\n\nBazen biraz yavaşlamak da ilerlemektir.\n\n#DailyScope #SokakKültürü #GününSözü", key="quote_caption")
        if st.button("✦ Görseli oluştur ve onaya gönder", type="primary", key="save_quote"):
            try:
                with st.spinner("Görsel hazırlanıyor ve onay kuyruğuna kaydediliyor..."):
                    item_id = save_quote_draft(db, quote.strip(), category, quote_caption)
                st.success("Söz görseli onay kuyruğuna eklendi: " + item_id)
                st.rerun()
            except Exception as exc:
                st.error("Söz taslağı oluşturulamadı: " + type(exc).__name__ + ": " + str(exc))
    if not news: st.info("Haber kaynağı şu an boş; söz stüdyosu kullanılabilir.")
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
    tabs=st.tabs(["Onay bekleyenler","Yayınlananlar","Yayınlama hataları","Reddedilenler"])
    for tab,status in zip(tabs,["PENDING_APPROVAL","PUBLISHED","PUBLICATION_FAILED","REJECTED"]):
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
                        if left.button("✓ Onayla ve Instagram'da yayınla",key="yes_"+row["id"],use_container_width=True):
                            try:
                                claimed=db.table(TABLE).update({
                                    "status":"PUBLISHING","human_approval":True,
                                    "approved_at":datetime.now(timezone.utc).isoformat(),
                                    "editor_note":note or row.get("editor_note","")
                                }).eq("id",row["id"]).eq("status","PENDING_APPROVAL").select("id,status").execute()
                                if not claimed.data:
                                    raise RuntimeError("Taslak başka bir işlem tarafından alınmış veya artık onay beklemiyor.")
                                result=publish_instagram_carousel(row)
                                db.table(TABLE).update({
                                    "status":"PUBLISHED","instagram_media_id":result["id"],
                                    "instagram_permalink":result.get("permalink",""),
                                    "published_at":datetime.now(timezone.utc).isoformat(),
                                    "publication_error":None
                                }).eq("id",row["id"]).eq("status","PUBLISHING").execute()
                                if result.get("permalink"):
                                    st.success("Instagram'da yayınlandı: "+result["permalink"])
                                else:
                                    st.success("Instagram yayını tamamlandı. Medya ID: "+result["id"])
                                st.rerun()
                            except Exception as e:
                                try:
                                    db.table(TABLE).update({
                                        "status":"PUBLICATION_FAILED",
                                        "publication_error":(type(e).__name__+": "+str(e))[:2000]
                                    }).eq("id",row["id"]).eq("status","PUBLISHING").execute()
                                except Exception:
                                    pass
                                st.error("Yayınlama tamamlanamadı. Yinelenen paylaşımı önlemek için otomatik tekrar yapılmadı. Hata: "+type(e).__name__+": "+str(e))
                        if right.button("✕ Reddet",key="no_"+row["id"],use_container_width=True):
                            try:
                                db.table(TABLE).update({"status":"REJECTED","human_approval":False,"rejected_at":datetime.now(timezone.utc).isoformat(),"editor_note":note or row.get("editor_note","")}).eq("id",row["id"]).eq("status","PENDING_APPROVAL").execute()
                                st.rerun()
                            except Exception as e: st.error("Ret kaydedilemedi: "+str(e))
                    else:
                        st.caption("Durum: "+status)
                        if status=="PUBLISHED" and row.get("instagram_permalink"):
                            st.markdown("[Instagram gönderisini aç ↗]("+row["instagram_permalink"]+")")
                        if status=="PUBLICATION_FAILED" and row.get("publication_error"):
                            st.error(row["publication_error"])
                    try:
                        st.download_button("⬇️ Görseller + açıklama paketini indir",data=zip_pack(row),file_name="DailyScope_"+row["id"][:8]+".zip",mime="application/zip",key="zip_"+row["id"],use_container_width=True)
                    except Exception as e: st.warning("Paket indirilemedi: "+str(e))
    st.info("Bu sürüm Instagram'a otomatik gönderi atmaz. Onaylanan paket, Instagram'da senin paylaşman için hazır tutulur.")

# Direct Meta carousel publishing is guarded by explicit editor approval.
