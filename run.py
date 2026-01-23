#!/usr/bin/env python3
"""
KinderCare Sync Web Application
Entry point for running the Flask development server.
"""

import webbrowser
import threading
from app import create_app

def open_browser(port):
    """Open the browser after a short delay."""
    import time
    time.sleep(1.5)
    webbrowser.open(f'http://localhost:{port}')

def main():
    """Run the Flask application."""
    app = create_app()

    port = app.config.get('PORT', 5000)
    debug = app.config.get('DEBUG', False)

    print(f"""
    ╔══════════════════════════════════════════════════╗
    ║        KinderCare Media Sync                     ║
    ║        Download your child's photos & videos     ║
    ╠══════════════════════════════════════════════════╣
    ║  Running at: http://localhost:{port:<18} ║
    ║  Press Ctrl+C to stop                            ║
    ╚══════════════════════════════════════════════════╝
    """)

    # Open browser automatically (in a separate thread to not block)
    if not debug:
        browser_thread = threading.Thread(target=open_browser, args=(port,))
        browser_thread.daemon = True
        browser_thread.start()

    # Run the Flask development server
    # Using 127.0.0.1 to ensure it's only accessible locally
    app.run(
        host='127.0.0.1',
        port=port,
        debug=debug,
        threaded=True  # Required for SSE to work properly
    )

if __name__ == '__main__':
    main()
