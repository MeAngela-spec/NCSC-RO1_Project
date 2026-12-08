"""Capture empty Experiment UI on a Windows build runner; no production data or accounts."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import threading

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from desktop_runtime import HostService
from self_check import Client


def capture():
    candidates=[Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe',
                Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Microsoft/Edge/Application/msedge.exe',
                Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Google/Chrome/Application/chrome.exe']
    browser=next((path for path in candidates if path.is_file()),None)
    if not browser:raise RuntimeError('No installed browser available for visual verification.')
    output=ROOT/'build/ui-review';output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='ncsc-visual-check-') as temp:
        service=HostService(Path(temp)/'data',port=0,address='127.0.0.1');service.start()
        proxy=None
        try:
            client=Client(service.local_url)
            client.request('/api/setup',{'username':'review.officer','name':'Review Officer','password':'temporary-review-password-123'})
            jar=next(handler.cookiejar for handler in client.opener.handlers if hasattr(handler,'cookiejar'))
            session='; '.join(cookie.name+'='+cookie.value for cookie in jar)
            class ReviewSession(BaseHTTPRequestHandler):
                def do_GET(self):
                    self.send_response(302)
                    if self.path=='/workspace':self.send_header('Set-Cookie',session+'; Path=/; HttpOnly; SameSite=Lax')
                    self.send_header('Location',service.local_url);self.end_headers()
                def log_message(self,*args):pass
            proxy=ThreadingHTTPServer(('127.0.0.1',0),ReviewSession)
            thread=threading.Thread(target=proxy.serve_forever,daemon=True);thread.start()
            for name,width,height,route in [('dashboard-1440',1440,900,'workspace'),('dashboard-1366',1366,768,'workspace'),('dashboard-390',390,844,'workspace'),('login-1366',1366,768,'login'),('login-390',390,844,'login')]:
                destination=output/(name+'.png')
                subprocess.run([str(browser),'--headless','--disable-gpu','--no-first-run','--no-default-browser-check',
                    '--hide-scrollbars','--window-size='+str(width)+','+str(height),'--virtual-time-budget=10000',
                    '--user-data-dir='+str(Path(temp)/name),'--screenshot='+str(destination),
                    'http://127.0.0.1:'+str(proxy.server_port)+'/'+route],timeout=90,check=True,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                if not destination.is_file():raise RuntimeError('No screenshot produced for '+name)
                print('Captured empty workspace:',name)
        finally:
            if proxy:proxy.shutdown();proxy.server_close()
            service.stop()

if __name__=='__main__':capture()
