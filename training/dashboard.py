"""Training dashboard -- stdlib only, no installs needed.

    python -m training.dashboard --shared-dir runs --port 8765

Open http://localhost:8765 (or http://<laptop-ip>:8765 from the other
laptop on the same Wi-Fi). Shows: both workers and what they are
training right now, per-job progress, live loss/MAE curves, finished
results vs the raw-model baselines, and overall queue progress.
Auto-refreshes every 5 seconds from the shared registry files.
"""

from __future__ import annotations

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from training.jobs import ROOT, Registry

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>ritu-weather training</title>
<style>
 body{font-family:system-ui,sans-serif;background:#0f1419;color:#e6e6e6;margin:20px}
 h1{font-size:20px} h2{font-size:15px;color:#9db4c8;margin-top:24px}
 .cards{display:flex;gap:12px;flex-wrap:wrap}
 .card{background:#1a222c;border:1px solid #2b3947;border-radius:8px;padding:12px;min-width:260px;flex:1}
 .bar{background:#2b3947;height:10px;border-radius:5px;overflow:hidden;margin:6px 0}
 .fill{background:#4da3ff;height:100%}
 table{border-collapse:collapse;width:100%;font-size:13px}
 td,th{border-bottom:1px solid #2b3947;padding:4px 8px;text-align:left}
 .done{color:#7ee787}.running{color:#4da3ff}.failed{color:#ff7b72}.pending{color:#8b949e}
 .stale{color:#ff7b72} small{color:#8b949e}
</style></head><body>
<h1>ritu-weather — training dashboard</h1>
<div id="summary"></div>
<h2>Workers</h2><div class="cards" id="workers"></div>
<h2>Live curve (selected job)</h2>
<select id="jobSel" onchange="draw()"></select>
<canvas id="chart" width="900" height="260" style="background:#1a222c;border:1px solid #2b3947;border-radius:8px;max-width:100%"></canvas>
<h2>Jobs</h2><div id="jobs"></div>
<script>
let STATE=null;
async function refresh(){
  STATE=await (await fetch('/api/state')).json();
  const jobs=Object.values(STATE.jobs);
  const n=s=>jobs.filter(j=>j.status===s).length;
  document.getElementById('summary').innerHTML=
    `<p>${n('done')} done · ${n('running')} running · ${n('failed')} failed · ${n('pending')} pending of ${jobs.length} jobs</p>`;
  const now=Date.now()/1000;
  document.getElementById('workers').innerHTML=Object.values(STATE.workers).map(w=>{
    const age=Math.round(now-(w.updated_at||0));
    const stale=age>120?' <span class=stale>(stale '+age+'s)</span>':'';
    return `<div class=card><b>${w.worker}</b>${stale}<br>
      ${w.phase||''} ${w.job_id?('· '+w.job_id):''}<br>
      <div class=bar><div class=fill style="width:${Math.round((w.progress||0)*100)}%"></div></div>
      <small>${w.detail||''} ${w.gpu_mem_gb?('· GPU '+w.gpu_mem_gb+' GB'):''} · updated ${age}s ago</small></div>`;
  }).join('')||'<p>No workers yet — start training on a laptop.</p>';
  const sel=document.getElementById('jobSel');
  const withMetrics=Object.keys(STATE.metrics).filter(k=>STATE.metrics[k].length>1);
  if(sel.dataset.built!==withMetrics.join()){
    sel.innerHTML=withMetrics.map(k=>`<option>${k}</option>`).join('');
    sel.dataset.built=withMetrics.join();
  }
  document.getElementById('jobs').innerHTML='<table><tr><th>job</th><th>status</th><th>worker</th><th>result</th></tr>'+
    jobs.sort((a,b)=>a.job_id.localeCompare(b.job_id)).map(j=>{
      const s=j.summary||{};
      const res=s.mae_persistence!==undefined?('MAE '+s.mae.toFixed(2)+' (persistence '+s.mae_persistence.toFixed(2)+')'):
                s.mae!==undefined?('MAE '+s.mae.toFixed(2)+' (raw '+(s.mae_raw??0).toFixed(2)+')'):
                s.brier!==undefined?('Brier '+s.brier.toFixed(3)+' (raw '+(s.brier_raw??0).toFixed(3)+')'):
                s.best_val_mae!==undefined?('val MAE '+s.best_val_mae.toFixed(3)):
                s.error?('<span class=failed>'+s.error.slice(0,60)+'</span>'):'';
      return `<tr><td>${j.job_id}</td><td class=${j.status}>${j.status}</td><td>${j.worker||''}</td><td>${res}</td></tr>`;
    }).join('')+'</table>';
  draw();
}
function draw(){
  if(!STATE)return;
  const id=document.getElementById('jobSel').value;
  const pts=(STATE.metrics[id]||[]).map(m=>m.val_mae??m.val).filter(v=>v!==undefined);
  const c=document.getElementById('chart'),ctx=c.getContext('2d');
  ctx.clearRect(0,0,c.width,c.height);
  if(pts.length<2){ctx.fillStyle='#8b949e';ctx.fillText('not enough points yet',20,30);return;}
  const min=Math.min(...pts),max=Math.max(...pts),pad=(max-min)*0.1+1e-6;
  ctx.strokeStyle='#4da3ff';ctx.lineWidth=2;ctx.beginPath();
  pts.forEach((v,i)=>{
    const x=20+i*(c.width-40)/(pts.length-1);
    const y=c.height-20-((v-min+pad)/((max-min)+2*pad))*(c.height-40);
    i?ctx.lineTo(x,y):ctx.moveTo(x,y);
  });
  ctx.stroke();
  ctx.fillStyle='#8b949e';
  ctx.fillText(id+'  min '+min.toFixed(3)+'  max '+max.toFixed(3)+'  last '+pts[pts.length-1].toFixed(3),20,18);
}
refresh(); setInterval(refresh,5000);
</script></body></html>"""


def make_handler(registry: Registry):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/api/state":
                body = json.dumps(registry.state()).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
            else:
                body = PAGE.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):  # keep console quiet
            pass

    return Handler


def _auto_pull(interval: int) -> None:
    """Background git pull so the other laptop's finished jobs appear
    on this dashboard without anyone pulling by hand."""
    import subprocess
    import threading

    def loop() -> None:
        while True:
            time.sleep(interval)
            subprocess.run(["git", "pull", "--rebase"], cwd=ROOT,
                           capture_output=True)

    threading.Thread(target=loop, daemon=True).start()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shared-dir", default="runs")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="0.0.0.0",
                    help="0.0.0.0 lets the other laptop view it on LAN")
    ap.add_argument("--sync", choices=["none", "git"], default="none",
                    help="git: auto-pull every --pull-seconds so the other "
                         "laptop's finished jobs show up automatically")
    ap.add_argument("--pull-seconds", type=int, default=30)
    args = ap.parse_args()
    if args.sync == "git":
        _auto_pull(args.pull_seconds)
        print(f"[sync] auto-pulling every {args.pull_seconds}s")
    registry = Registry(args.shared_dir)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(registry))
    print(f"Dashboard: http://localhost:{args.port}  "
          f"(shared dir: {Path(args.shared_dir).resolve()})")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
