import socket
import threading
from datetime import datetime

# --- Configuration ---
HOST = '0.0.0.0'
PORT = 8080
BUFFER_SIZE = 4096
# ---

def get_host_port(request_line, headers):
    for header_line in headers:
        if header_line.lower().startswith(b"host:"):
            host_header = header_line.split(b":", 1)[1].strip()
            if b":" in host_header:
                host, port = host_header.split(b":")
                return host.decode('utf-8'), int(port)
            else:
                return host_header.decode('utf-8'), 80
    return None, None

def forward_data(source_socket, dest_socket, finished_event):
    """
    A simple "data pump" function.
    It now accepts 'finished_event' to signal when it's done.
    """
    try:
        while True:
            data = source_socket.recv(BUFFER_SIZE)
            if not data:
                break
            dest_socket.sendall(data)
    except Exception as e:
        pass
        # print(f"[PUMP THREAD ERROR] {e}")
    finally:
        # Signal to the main thread that this pump has finished
        finished_event.set()
        # We don't close sockets here anymore

def handle_https_tunnel(conn, request_line, remote_host, remote_port):
    """
    This function blocks until the tunnel is closed.
    """
    # print(f"[THREAD] Mode 2: CONNECT requested to {remote_host}:{remote_port}")
    remote_socket = None
    
    try:
        remote_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        remote_socket.connect((remote_host, remote_port))
        # print(f"[THREAD] Tunnel connected. Sending 200 OK to browser.")
        conn.sendall(b"HTTP/1.1 200 OK\r\n\r\n")
        
    except socket.error as e:
        # print(f"[THREAD ERROR] Could not connect to {remote_host}:{remote_port} - {e}")
        conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
        if remote_socket:
            remote_socket.close()
        conn.close() # Close browser connection on error
        return # Exit

    # Create an event to wait on
    finished_event = threading.Event()
    
    # print(f"[THREAD] Spawning tunnel pump threads...")
    
    # Thread A: Browser -> Remote Server
    uplink_thread = threading.Thread(target=forward_data, args=(conn, remote_socket, finished_event))
    uplink_thread.daemon = True
    uplink_thread.start()
    
    # Thread B: Remote Server -> Browser
    downlink_thread = threading.Thread(target=forward_data, args=(remote_socket, conn, finished_event))
    downlink_thread.daemon = True
    downlink_thread.start()
    
    # --- THIS IS NEW ---
    # Wait here until one of the threads calls finished_event.set()
    finished_event.wait()
    
    # print(f"[THREAD] Tunnel finished. Closing remote socket.")
    remote_socket.close()
    # We let handle_client close 'conn'


def handle_client(conn, addr):
    """
    Handles a single client connection.
    This function is responsible for all cleanup.
    """
    # print(f"\n[NEW WORKER THREAD] Handling connection from: {addr}")
    
    request_line = b""
    browser_reader = None # Define it here to use in the fix
    try:
        browser_reader = conn.makefile('rb', 0)
        request_line = browser_reader.readline()
        
        if not request_line:
            conn.close()
            return
            
        print(f"{datetime.now()} - >>> {request_line.decode('utf-8', errors='ignore').strip()}")
        
    except Exception as e:
        # print(f"[THREAD ERROR] Failed to read from browser: {e}")
        conn.close()
        return

    # --- LOGIC SPLIT (AND CLEANUP) ---
    
    try:
        if request_line.startswith(b"CONNECT"):
            # The HTTPS Connect case : 
            try:
                # Consume and discard the rest of the browser's headers
                # We don't need them, but we MUST read them to clear the buffer.
                # print(f"[THREAD] Consuming remaining headers for CONNECT...")
                while True:
                    line = browser_reader.readline()
                    if line == b"\r\n": # Stop at the blank line
                        break
            
                _, dest, _ = request_line.split()
                remote_host, remote_port_str = dest.split(b":")
                remote_port = int(remote_port_str)
                
                # This function now blocks until the tunnel is done
                handle_https_tunnel(conn, request_line, remote_host.decode('utf-8'), remote_port)
                
            except Exception as e:
                pass
                # print(f"[THREAD ERROR] Failed to parse CONNECT request: {e}")

        else:
            # The HTTP Case
            
            headers = []
            try:
                # This loop is different: it READS and STORES the headers
                while True:
                    line = browser_reader.readline()
                    headers.append(line)
                    if line == b"\r\n":
                        break
            except Exception as e:
                # print(f"[THREAD ERROR] Failed to read headers: {e}")
                return # 'finally' will still run

            remote_host, remote_port = get_host_port(request_line, headers)
            if not remote_host or not remote_port:
                # print(f"[THREAD ERROR] Could not parse host/port from request.")
                return # 'finally' will still run
                
            # print(f"[THREAD] Mode 1: Connecting to remote: {remote_host}:{remote_port}")

            remote_socket = None
            try:
                remote_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                remote_socket.connect((remote_host, remote_port))
                
                modified_request_line = b" ".join(request_line.split()[:2]) + b" HTTP/1.0\r\n"
                remote_socket.send(modified_request_line)
                
                for line in headers:
                    if line.lower().startswith(b"proxy-connection:"):
                        remote_socket.send(b"Proxy-Connection: close\r\n")
                    elif line.lower().startswith(b"connection:"):
                        remote_socket.send(b"Connection: close\r\n")
                    else:
                        remote_socket.send(line)
                
                # print(f"[THREAD] Streaming response from {remote_host} to browser...")
                while True:
                    data = remote_socket.recv(BUFFER_SIZE)
                    if not data:
                        break
                    conn.send(data)
                # print(f"[THREAD] Stream finished.")
                    
            except socket.error as e:
                pass
                # print(f"[THREAD ERROR] Error during Mode 1 operation: {e}")
            finally:
                if remote_socket:
                    remote_socket.close()
    
    finally:
        conn.close()
        # print(f"[THREAD CLOSING] Closed browser connection for {addr}")

def start_server():
    """
    Starts the main server, listens for connections,
    and spawns new threads.
    """
    try:
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((HOST, PORT))
        server_socket.listen(5)
        print(f"Server is listening on {HOST}:{PORT}...")

    except socket.error as e:
        # print(f"Failed to create or bind socket: {e}")
        return

    while True:
        try:
            conn, addr = server_socket.accept()
            client_thread = threading.Thread(target=handle_client, args=(conn, addr))
            client_thread.daemon = True
            client_thread.start()
            
        except KeyboardInterrupt:
            # print("\nShutting down server...")
            server_socket.close()
            break
        except Exception as e:
            # print(f"An error occurred in main loop: {e}")
            break

# --- Start the server ---
if __name__ == "__main__":
    start_server()
