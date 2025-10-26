# HTTP/S Proxy Server in Python

This is a simple, concurrent HTTP/S proxy server built from scratch in Python using only the `socket` and `threading` libraries, as per the assignment requirements.

## Summary

This program acts as an "interposition" server that a web browser can be configured to use. It handles all outgoing web traffic, logs requests, and forwards data between the client (browser) and the origin web server. It is capable of handling both standard `http://` traffic and secure `https://` traffic.

## Features

  * **HTTP (Mode 1) Proxying**: Correctly parses and forwards standard HTTP `GET` requests.
  * **HTTPS (Mode 2) Tunneling**: Correctly handles the HTTP `CONNECT` method to establish a "tunnel" for secure HTTPS traffic. The proxy does not decrypt this traffic; it simply passes the encrypted bytes back and forth.
  * **Concurrent**: Uses a thread-per-client model (`threading`) to handle multiple browser requests simultaneously, preventing one slow request from blocking others.
  * **Connection Management**: Disables persistent connections (Keep-Alive) by modifying headers as required. It changes `HTTP/1.1` to `HTTP/1.0` and forces `Connection: close` and `Proxy-Connection: close` to simplify connection handling.
  * **Required Output**: Logs the first line of every incoming request to the console, prefixed with ` >>>  `.
  * **Robust Error Handling**: Correctly sends an `HTTP 502 Bad Gateway` response to the browser if it fails to connect to a requested server (e.g., in a `CONNECT` request).

## Prerequisites

  * Python 3.x

## How to Run

1.  Save the code in a file (e.g., `proxy.py`).
2.  Run the script from your terminal:
    ```bash
    python proxy.py
    ```
3.  The server will start and print a message:
    ```
    Server is listening on 0.0.0.0:8080...
    ```
    The server is now running, listening for connections on port `8080` from any IP address on your network.

## How to Test

To use the proxy, you must configure your web browser's network settings.

1.  **Configure Your Browser** (Example for Firefox):

      * Go to `Settings` \> `General` \> `Network Settings` \> `Settings...`
      * Select **"Manual proxy configuration"**.
      * **HTTP Proxy**: Enter `localhost` (if testing on the same machine) or the server's local IP (e.g., `192.168.1.5` if testing from another machine).
      * **Port**: `8080`
      * **IMPORTANT**: Check the box that says **"Also use this proxy for HTTPS"** (or "Use this proxy server for all protocols").
      * Click `OK`.

2.  **Test Mode 1 (HTTP):**

      * In your browser, visit `http://neverssl.com`.
      * The page should load correctly.

3.  **Test Mode 2 (HTTPS):**

      * In a new tab, visit `https://www.google.com` or `https://www.wikipedia.org`.
      * The page should load correctly.

4.  **Check Your Terminal:**

      * Look back at the terminal where `proxy.py` is running. You will see the output for all the requests your browser made, formatted with `>>>`:

    ```
    Server is listening on 0.0.0.0:8080...
    >>> CONNECT www.google.com:443 HTTP/1.1
    >>> GET http://neverssl.com/ HTTP/1.1
    >>> GET /online HTTP/1.1
    ...
    ```