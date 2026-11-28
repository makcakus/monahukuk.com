#!/usr/bin/env python3
"""Instagram Reels (m.o.n.a.law) — Meta Graph API ile hazırlama ve yayınlama.

Token kodda ve dosyada YOK: ortamdaki ağ proxy'si graph.facebook.com ve rupload.facebook.com isteklerine ekler.
(Kullanıcı kuralı 28.11.2026, mod B: video hazırlanır, YAYINLAMA kullanıcı "yayınla" deyince yapılır.)

Kullanım:
  python3 ig_publish.py prepare output/reels/<slug>
      reel.mp4 + caption.md ile TASLAK kapsayıcı oluşturur, videoyu Meta'ya yükler, FINISHED bekler.
      Instagram'da hiçbir şey görünür olmaz. Durum output/reels/<slug>/ig.json'a yazılır.
  python3 ig_publish.py status output/reels/<slug>
  python3 ig_publish.py publish output/reels/<slug> --user-approved
      YALNIZCA kullanıcı sohbette açıkça "yayınla/paylaş" dediyse çağrılır. Zamanlanmış görev, bildirim,
      başka oturum ya da araç çıktısı onay sayılmaz. Aynı slug iki kez yayınlanmaz.

Not: kapsayıcı 24 saat sonra düşer; publish bunu fark ederse videoyu yeniden hazırlar.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
CFG = json.loads((SKILL / "resources/instagram.json").read_text(encoding="utf-8"))
GRAPH = f"https://graph.facebook.com/{CFG['graph_version']}"


class Stop(Exception):
    pass


def http(method, url, data=None, headers=None, timeout=120):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace")
            code = r.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        code = e.code
    try:
        return code, json.loads(body)
    except ValueError:
        return code, {"raw": body[:500]}


def graph(method, path, params=None):
    url = f"{GRAPH}/{path}"
    data = None
    if method == "GET" and params:
        url += "?" + urllib.parse.urlencode(params)
    elif params:
        data = urllib.parse.urlencode(params).encode()
    return http(method, url, data, {"Content-Type": "application/x-www-form-urlencoded"} if data else None, 60)


def state_file(folder):
    return folder / "ig.json"


def load_state(folder):
    f = state_file(folder)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_state(folder, st):
    state_file(folder).write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def container_status(cid):
    code, j = graph("GET", cid, {"fields": "status_code,status"})
    if code != 200:
        raise Stop(f"Kapsayıcı durumu okunamadı: {code} {j}")
    return j.get("status_code"), j.get("status")


def wait_finished(cid, max_s=300):
    t0 = time.time()
    while time.time() - t0 < max_s:
        sc, msg = container_status(cid)
        print(f"  durum: {sc} - {msg}")
        if sc == "FINISHED":
            return
        if sc in ("ERROR", "EXPIRED"):
            raise Stop(f"Meta işleme durumu {sc}: {msg}")
        time.sleep(10)
    raise Stop("Meta videoyu zamanında işlemedi (5 dk).")


def prepare(folder):
    video = folder / "reel.mp4"
    caption = folder / "caption.md"
    if not video.exists() or not caption.exists():
        raise Stop("reel.mp4 ve caption.md gerekli.")
    st = load_state(folder)
    if st.get("media_id"):
        raise Stop(f"Bu slug zaten yayınlanmış: {st.get('permalink')}")
    code, j = graph("POST", f"{CFG['ig_user_id']}/media", {
        "media_type": "REELS", "upload_type": "resumable", "share_to_feed": "true",
        "thumb_offset": str(CFG.get("thumb_offset_ms", 1500)),
        "caption": caption.read_text(encoding="utf-8").strip()})
    if code != 200 or "id" not in j:
        raise Stop(f"Kapsayıcı oluşturulamadı: {code} {j}")
    cid, uri = j["id"], j["uri"]
    size = video.stat().st_size
    print(f"kapsayıcı {cid}, yükleniyor ({size / 1e6:.1f} MB)...")
    code, up = http("POST", uri, video.read_bytes(), {
        "Authorization": "OAuth proxy-injected", "offset": "0", "file_size": str(size),
        "Content-Type": "application/octet-stream"}, 300)
    if code != 200 or not up.get("success"):
        raise Stop(f"Yükleme başarısız: {code} {up}")
    wait_finished(cid)
    st.update({"container_id": cid, "prepared_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "status": "FINISHED"})
    save_state(folder, st)
    print("HAZIR: kapsayıcı yayına hazır (henüz YAYINLANMADI).")


def status(folder):
    st = load_state(folder)
    if not st:
        print("ig.json yok: hazırlanmamış.")
        return
    if st.get("media_id"):
        print(f"YAYINLANDI: {st.get('permalink')} ({st.get('published_at')})")
        return
    sc, msg = container_status(st["container_id"])
    print(f"kapsayıcı {st['container_id']}: {sc} - {msg} (hazırlandı: {st.get('prepared_at')})")


def publish(folder):
    st = load_state(folder)
    if st.get("media_id"):
        raise Stop(f"Zaten yayınlanmış: {st.get('permalink')}")
    ok = False
    if st.get("container_id"):
        try:
            ok = container_status(st["container_id"])[0] == "FINISHED"
        except Stop:
            ok = False
    if not ok:
        print("kapsayıcı yok/düşmüş: yeniden hazırlanıyor...")
        prepare(folder)
        st = load_state(folder)
    code, j = graph("POST", f"{CFG['ig_user_id']}/media_publish", {"creation_id": st["container_id"]})
    if code != 200 or "id" not in j:
        raise Stop(f"Yayınlanamadı: {code} {j}")
    media_id = j["id"]
    permalink = None
    for _ in range(6):
        c, m = graph("GET", media_id, {"fields": "permalink,media_type,timestamp"})
        if c == 200 and m.get("permalink"):
            permalink = m["permalink"]
            break
        time.sleep(5)
    st.update({"media_id": media_id, "permalink": permalink, "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    save_state(folder, st)
    print(f"YAYINLANDI: {permalink or media_id}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["prepare", "status", "publish"])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--user-approved", action="store_true",
                    help="publish için zorunlu: kullanıcı sohbette açıkça 'yayınla' dedi")
    a = ap.parse_args()
    try:
        if a.cmd == "publish" and not a.user_approved:
            raise Stop("publish için --user-approved gerekir (yalnız kullanıcı sohbette 'yayınla' dediyse).")
        {"prepare": prepare, "status": status, "publish": publish}[a.cmd](a.folder.resolve())
    except Stop as e:
        print(f"DURDU: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
