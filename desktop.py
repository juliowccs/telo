import threading

import webview

import server


def main() -> None:
    httpd = server.create_server("127.0.0.1", 0)
    port = httpd.server_port

    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    try:
        webview.create_window(
            "Telo",
            f"http://127.0.0.1:{port}",
            width=1200,
            height=780,
            min_size=(900, 600),
        )
        webview.start(gui="edgechromium")
    finally:
        server.monitor_controller.stop()
        httpd.shutdown()
        httpd.server_close()


if __name__ == "__main__":
    main()
