import subprocess
import sys
import time
import os

def start_cloudflared_tunnel():
    token = os.environ.get('CF_TUNNEL_TOKEN')
    if not token:
        # Đọc từ file .env nếu có
        try:
            with open('.env', 'r') as f:
                for line in f:
                    if line.startswith('CF_TUNNEL_TOKEN='):
                        token = line.split('=', 1)[1].strip().strip('"').strip("'")
                        break
        except Exception:
            pass
            
    if not token:
        print("[!] Không tìm thấy CF_TUNNEL_TOKEN trong .env. Bỏ qua chạy Cloudflare Tunnel.")
        return None
        
    print("\n[*] Đang khởi động Cloudflare Tunnel...")
    if not os.path.exists("cloudflared"):
        print("[*] Lần đầu tiên chạy: Đang tải cloudflared (khoảng 30MB)...")
        subprocess.run(["curl", "-L", "-o", "cloudflared", "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"])
        subprocess.run(["chmod", "+x", "cloudflared"])
        print("[+] Đã tải xong cloudflared!")
        
    tunnel_process = subprocess.Popen(["./cloudflared", "tunnel", "--no-autoupdate", "run", "--token", token])
    return tunnel_process

def main():
    print("==================================")
    print("  KIỂM TRA KẾT NỐI MẠNG (TEST)   ")
    print("==================================")
    
    try:
        import urllib.request
        print("[*] Đang kiểm tra kết nối tới Cloudflare...")
        
        # Thử tải danh sách IP của Cloudflare (vừa test mạng, vừa test DNS)
        req = urllib.request.Request("https://www.cloudflare.com/ips-v4", headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            ips = response.read().decode('utf-8').strip().split('\n')
            print(f"[+] Kết nối mạng bình thường! Tải thành công {len(ips)} dải IP từ Cloudflare.")
    except Exception as e:
        print(f"[-] LỖI MẠNG: Không thể kết nối tới Cloudflare. Chi tiết: {e}")
    
    print("\n==================================")
    print("  BẮT ĐẦU CHẠY APP PYTHON CỦA BẠN ")
    print("==================================")
    print("Starting Django Server and Discord Bot concurrently...")

    python_exe = sys.executable

    print("[*] Collecting static files...")
    subprocess.run([python_exe, "manage.py", "collectstatic", "--noinput"])

    print("[*] Running database migrations...")
    subprocess.run([python_exe, "manage.py", "migrate"])

    port = os.environ.get('SERVER_PORT', '8000')

    django_cmd = [python_exe, "manage.py", "runserver", f"0.0.0.0:{port}"]
    bot_cmd = [python_exe, "bot.py"]

    tunnel_process = start_cloudflared_tunnel()

    try:
        print(f"[*] Starting Django server: {' '.join(django_cmd)}")
        django_process = subprocess.Popen(django_cmd)
        
        time.sleep(1)
        
        print(f"[*] Starting Discord bot: {' '.join(bot_cmd)}")
        bot_process = subprocess.Popen(bot_cmd)

        django_process.wait()
        bot_process.wait()

    except KeyboardInterrupt:
        print("\n[!] Shutting down processes...")
        django_process.terminate()
        bot_process.terminate()
        if tunnel_process:
            tunnel_process.terminate()
        
        django_process.wait(timeout=5)
        bot_process.wait(timeout=5)
        if tunnel_process:
            tunnel_process.wait(timeout=5)
        print("Shutdown complete.")
    except Exception as e:
        print(f"An error occurred: {e}")
        try:
            django_process.terminate()
            bot_process.terminate()
            if tunnel_process:
                tunnel_process.terminate()
        except:
            pass

if __name__ == "__main__":
    # Ensure bot.py exists to prevent immediate crash
    if not os.path.exists("bot.py"):
        print("Warning: bot.py does not exist in the current directory.")
        print("Please create bot.py before running this script.")
        
    main()
