"""Write a portable offline slideshow alongside exported PNGs."""

import base64
import json


def gallery(path, slides):
    pages = []
    for slide in slides:
        key = slide["id"]
        raw = (path / (key + ".png")).read_bytes()
        pages.append([key, slide["duration_seconds"], base64.b64encode(raw).decode()])
    attribution = ""
    if any(slide["id"] == "crypto.watchlist" for slide in slides):
        attribution = '<a style="color:#97a9be" href="https://www.coingecko.com/en/api">Data provided by CoinGecko</a>'
    (path / "index.html").write_text(
        """<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FrameDeck · Slide preview</title>
<style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#070c15;color:#eff5fc;font:15px system-ui}
main{width:min(92vw,480px)} header,nav{display:flex;align-items:center;justify-content:space-between;margin:20px 0}
img{width:100%;height:auto;display:block;outline:1px solid #314258;border-radius:8px}
b{color:#4fcdeb;font-size:19px}span{color:#97a9be}button{cursor:pointer;color:inherit;background:#19263a;border:0;border-radius:8px;padding:11px 16px}button:hover{background:#314258}
</style>
<main><header><b>FrameDeck</b><span id="title"></span></header>
<img width="480" height="320" alt="Dashboard slide" id="page">
<nav><button onclick="go(-1)">← Back</button><button id="play" onclick="toggle()">Pause</button><button onclick="go(1)">Next →</button></nav>"""
        + attribution
        + """</main>
<script>
const pages="""
        + json.dumps(pages)
        + """;
let index=0,playing=true,timer;
function go(step){
 clearTimeout(timer);
 index=(index+step+pages.length)%pages.length;
 const [name,seconds,png]=pages[index];
 document.getElementById('title').textContent=(index+1)+' / '+pages.length+'   ·   '+name;
 document.getElementById('page').src='data:image/png;base64,'+png;
 if(playing)timer=setTimeout(()=>go(1),seconds*1000);
}
function toggle(){playing=!playing;document.getElementById('play').textContent=playing?'Pause':'Play';go(0)}
document.onkeydown=e=>{if(e.key==='ArrowLeft')go(-1);if(e.key==='ArrowRight')go(1)};
go(0)
</script>""",
        encoding="utf-8",
    )
