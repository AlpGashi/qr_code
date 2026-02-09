import cv2
import numpy as np
from pyzbar.pyzbar import decode
import pyshorteners
import requests
from io import BytesIO
import time
import json
from datetime import datetime
import threading
import sys

class iPhoneWebcamScanner:
    def __init__(self):
        self.shortener = pyshorteners.Shortener()
        self.scanned_codes = set()
        self.output_file = "scanned_qr_codes.json"
        self.is_scanning = True
        
    def shorten_url(self, url):
        """Shorten URL using available services"""
        try:
            # Try multiple shortening services
            try:
                shortened = self.shortener.tinyurl.short(url)
                return shortened
            except:
                try:
                    shortened = self.shortener.isgd.short(url)
                    return shortened
                except:
                    return url
        except Exception as e:
            print(f"Error shortening URL: {e}")
            return url
    
    def save_result(self, qr_data, shortened=None):
        """Save scan result"""
        result = {
            "timestamp": datetime.now().isoformat(),
            "original": qr_data,
            "shortened": shortened if shortened else qr_data,
            "is_url": qr_data.startswith(('http://', 'https://'))
        }
        
        # Save to JSON
        try:
            with open(self.output_file, 'r') as f:
                data = json.load(f)
        except:
            data = []
        
        data.append(result)
        
        with open(self.output_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        # Also save to text file
        with open("scan_log.txt", "a") as f:
            f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]\n")
            f.write(f"Original: {qr_data}\n")
            if shortened and shortened != qr_data:
                f.write(f"Shortened: {shortened}\n")
            f.write("-" * 50 + "\n")
        
        return result
    
    def scan_from_droidcam(self, ip_address="192.168.1.100", port=4747):
        """
        Connect to DroidCam on iPhone
        Install DroidCam from App Store (free version works)
        """
        print("=" * 60)
        print("iPhone DroidCam QR Scanner")
        print("=" * 60)
        print("\nSetup Instructions:")
        print("1. Install 'DroidCam' from App Store (free)")
        print("2. Connect iPhone and PC to same WiFi")
        print("3. Open DroidCam on iPhone")
        print("4. Note the IP address shown in the app")
        print("5. Make sure to grant camera permissions")
        print("=" * 60)
        
        if not ip_address:
            ip_address = input("Enter iPhone IP address (from DroidCam app): ").strip()
        
        # DroidCam video stream URL
        video_url = f"http://{ip_address}:{port}/video"
        
        print(f"\nConnecting to: {video_url}")
        print("Press Ctrl+C to stop scanning\n")
        
        self.stream_and_scan(video_url)
    
    def scan_from_ip_webcam(self, ip_address="192.168.1.100", port=8080):
        """
        Connect to IP Webcam on iPhone
        Install 'IP Webcam' from App Store (free)
        """
        print("=" * 60)
        print("iPhone IP Webcam QR Scanner")
        print("=" * 60)
        print("\nSetup Instructions:")
        print("1. Install 'IP Webcam' from App Store (free)")
        print("2. Open the app and tap 'Start Server'")
        print("3. Connect iPhone and PC to same WiFi")
        print("4. Note the IP address shown in the app")
        print("=" * 60)
        
        if not ip_address:
            ip_address = input("Enter iPhone IP address (from IP Webcam): ").strip()
            port = input("Enter port (default 8080): ").strip() or "8080"
        
        # IP Webcam video stream URL
        video_url = f"http://{ip_address}:{port}/video"
        
        print(f"\nConnecting to: {video_url}")
        print("Press Ctrl+C to stop scanning\n")
        
        self.stream_and_scan(video_url)
    
    def stream_and_scan(self, video_url):
        """Main scanning function"""
        # Create video capture from stream
        cap = cv2.VideoCapture(video_url)
        
        if not cap.isOpened():
            print(f"Error: Cannot open video stream: {video_url}")
            print("\nTroubleshooting:")
            print("1. Make sure iPhone and PC are on same WiFi")
            print("2. Check if firewall is blocking connection")
            print("3. Verify IP address and port")
            print("4. Ensure app is running on iPhone")
            return
        
        print("Connected successfully! Scanning for QR codes...")
        print("-" * 60)
        
        last_scan_time = {}
        scan_cooldown = 3  # seconds
        
        try:
            while self.is_scanning:
                ret, frame = cap.read()
                
                if not ret:
                    print("Lost connection. Trying to reconnect...")
                    time.sleep(2)
                    cap = cv2.VideoCapture(video_url)
                    continue
                
                # Resize for better performance
                frame = cv2.resize(frame, (640, 480))
                
                # Convert to grayscale for better QR detection
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                
                # Detect QR codes
                decoded_objects = decode(gray)
                
                current_time = time.time()
                
                for obj in decoded_objects:
                    try:
                        qr_data = obj.data.decode('utf-8')
                        
                        # Check cooldown for this specific QR code
                        if (qr_data in last_scan_time and 
                            current_time - last_scan_time[qr_data] < scan_cooldown):
                            continue
                        
                        last_scan_time[qr_data] = current_time
                        
                        # Draw bounding box
                        points = obj.polygon
                        if len(points) == 4:
                            pts = np.array(points, np.int32)
                            pts = pts.reshape((-1, 1, 2))
                            cv2.polylines(frame, [pts], True, (0, 255, 0), 3)
                        
                        # Add text to frame
                        cv2.putText(frame, "QR Code Detected", (10, 30),
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                        
                        print(f"\n{'='*50}")
                        print(f"QR Code Found: {qr_data[:50]}..." if len(qr_data) > 50 else f"QR Code Found: {qr_data}")
                        
                        # Check if it's a URL and shorten it
                        if qr_data.startswith(('http://', 'https://')):
                            shortened = self.shorten_url(qr_data)
                            result = self.save_result(qr_data, shortened)
                            print(f"✓ Shortened URL: {shortened}")
                            print(f"✓ Saved to file")
                        else:
                            result = self.save_result(qr_data)
                            print(f"✓ Saved (not a URL)")
                        
                        # Show preview of QR content
                        print(f"Full content: {qr_data}")
                        
                    except Exception as e:
                        print(f"Error processing QR code: {e}")
                
                # Display the video feed
                cv2.imshow('iPhone Camera - QR Scanner (Press Q to quit)', frame)
                
                # Check for quit command
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    print("\nStopping scanner...")
                    break
                    
        except KeyboardInterrupt:
            print("\nScanner stopped by user")
        except Exception as e:
            print(f"Error: {e}")
        finally:
            cap.release()
            cv2.destroyAllWindows()
            self.is_scanning = False
    
    def run_automatic_discovery(self):
        """Try to automatically discover iPhone on network"""
        print("\nAttempting to discover iPhone on network...")
        
        # Common ports used by these apps
        common_ports = {
            'droidcam': 4747,
            'ipwebcam': 8080,
            'manycam': 5454
        }
        
        # Common local IP ranges
        ip_base = "192.168.1."
        
        for i in range(1, 255):
            if not self.is_scanning:
                break
                
            ip = f"{ip_base}{i}"
            
            for app_name, port in common_ports.items():
                try:
                    url = f"http://{ip}:{port}/"
                    response = requests.get(url, timeout=1)
                    if response.status_code == 200:
                        print(f"Found device at {ip}:{port} (likely {app_name})")
                        return ip, port, app_name
                except:
                    continue
        
        return None, None, None
    
    def interactive_mode(self):
        """Run in interactive mode"""
        print("=" * 60)
        print("iPhone QR Code Scanner")
        print("No PC Software Required!")
        print("=" * 60)
        
        while True:
            print("\nSelect an option:")
            print("1. Use DroidCam (Recommended - Free)")
            print("2. Use IP Webcam (Free)")
            print("3. Auto-discover iPhone on network")
            print("4. View scan history")
            print("5. Exit")
            
            choice = input("\nEnter choice (1-5): ").strip()
            
            if choice == "1":
                ip = input("Enter iPhone IP (press Enter for auto): ").strip()
                if not ip:
                    print("Auto-discovery for DroidCam...")
                    ip, port, app = self.run_automatic_discovery()
                    if ip:
                        self.scan_from_droidcam(ip, 4747)
                    else:
                        print("Could not auto-discover. Please enter IP manually.")
                        ip = input("Enter iPhone IP: ").strip()
                        self.scan_from_droidcam(ip)
                else:
                    self.scan_from_droidcam(ip)
            
            elif choice == "2":
                ip = input("Enter iPhone IP (press Enter for auto): ").strip()
                if not ip:
                    print("Auto-discovery for IP Webcam...")
                    ip, port, app = self.run_automatic_discovery()
                    if ip:
                        self.scan_from_ip_webcam(ip, 8080)
                    else:
                        print("Could not auto-discover. Please enter IP manually.")
                        ip = input("Enter iPhone IP: ").strip()
                        port = input("Enter port (default 8080): ").strip() or "8080"
                        self.scan_from_ip_webcam(ip, int(port))
                else:
                    port = input("Enter port (default 8080): ").strip() or "8080"
                    self.scan_from_ip_webcam(ip, int(port))
            
            elif choice == "3":
                ip, port, app = self.run_automatic_discovery()
                if ip:
                    print(f"Found: {app} at {ip}:{port}")
                    if app == 'droidcam':
                        self.scan_from_droidcam(ip, port)
                    else:
                        self.scan_from_ip_webcam(ip, port)
                else:
                    print("No iPhone found on network.")
            
            elif choice == "4":
                try:
                    with open(self.output_file, 'r') as f:
                        data = json.load(f)
                    
                    print(f"\nScan History ({len(data)} scans):")
                    for i, scan in enumerate(data[-10:], 1):  # Show last 10
                        ts = datetime.fromisoformat(scan['timestamp']).strftime('%H:%M:%S')
                        original = scan['original'][:40] + "..." if len(scan['original']) > 40 else scan['original']
                        print(f"{i}. [{ts}] {original}")
                    
                    if data:
                        print(f"\nAll results saved in: {self.output_file}")
                except:
                    print("No scan history found.")
            
            elif choice == "5":
                print("Exiting...")
                break
            
            else:
                print("Invalid choice. Please try again.")

def main():
    # Install required packages if missing
    required_packages = ['opencv-python', 'pyzbar', 'numpy', 'pyshorteners', 'requests']
    
    print("Checking for required packages...")
    import subprocess
    import sys
    
    for package in required_packages:
        try:
            __import__(package.replace('-', '_').split('[')[0])
        except ImportError:
            print(f"Installing {package}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
    
    scanner = iPhoneWebcamScanner()
    scanner.interactive_mode()

if __name__ == "__main__":
    main()