#!/usr/bin/env python3
"""
Simple HTTP server for serving the dashboard_fresh.html on port 5001
This allows the dashboard to run independently and connect to the API
"""

import http.server
import socketserver
import os
import sys
from urllib.parse import urlparse

class DashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.getcwd(), **kwargs)
    
    def end_headers(self):
        # Add CORS headers to allow API connections
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        super().end_headers()
    
    def do_GET(self):
        # Serve dashboard_fresh.html as the default page
        if self.path == '/' or self.path == '/dashboard':
            self.path = '/dashboard_fresh.html'
        return super().do_GET()

def start_dashboard_server(port=5002):
    """Start the dashboard server on the specified port"""
    try:
        with socketserver.TCPServer(("", port), DashboardHandler) as httpd:
            print(f"🚀 Dashboard server starting on http://localhost:{port}")
            print(f"📊 Serving dashboard from: {os.getcwd()}")
            print(f"🔗 Dashboard URL: http://localhost:{port}/dashboard_fresh.html")
            print(f"🔌 API should be running on: http://localhost:5001")
            print("Press Ctrl+C to stop the server")
            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑 Dashboard server stopped")
    except OSError as e:
        if e.errno == 10048:  # Port already in use
            print(f"❌ Port {port} is already in use. Please stop other services or use a different port.")
            sys.exit(1)
        else:
            raise

if __name__ == "__main__":
    # Check if a custom port is provided
    port = 5002
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print("Invalid port number. Using default port 5002.")
    
    start_dashboard_server(port)
