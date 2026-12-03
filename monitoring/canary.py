from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path!='/health':self.send_response(404);self.end_headers();return
  down=Path('/home/ubuntu/project-doctor/drill.down').exists();body=b'{"status":"down","reason":"controlled_drill"}' if down else b'{"status":"up"}'
  self.send_response(503 if down else 200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def log_message(self,*args):pass
ThreadingHTTPServer(('172.21.0.1',3119),Handler).serve_forever()
