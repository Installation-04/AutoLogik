"""Lanceur de bureau : démarre le serveur local sur un port libre et ouvre une fenêtre (WebView2) ou le navigateur."""
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Bridge:
    """Exposé à l'interface : met le nom du programme ouvert dans la barre de titre de la fenêtre Windows."""

    window = None

    def set_title(self, title: str) -> None:
        if self.window is not None:
            self.window.set_title(str(title)[:200])


def main() -> None:
    import uvicorn

    from backend.main import app

    port = int(os.environ.get("AUTOLOGIK_PORT") or free_port())
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None))
    threading.Thread(target=server.run, daemon=True).start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):  # attend que l'API réponde
        try:
            urllib.request.urlopen(f"{url}/health", timeout=0.5)
            break
        except OSError:
            time.sleep(0.1)
    try:
        import webview

        bridge = Bridge()
        bridge.window = webview.create_window("AutoLogik", url, width=1440, height=900, min_size=(1000, 640), js_api=bridge)
        webview.start()
    except Exception:  # pywebview/WebView2 absent : repli sur le navigateur
        webbrowser.open(url)
        try:
            while server.started or not server.should_exit:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    server.should_exit = True


if __name__ == "__main__":
    sys.exit(main())
