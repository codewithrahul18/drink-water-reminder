import argparse
import os
import random
import signal
import subprocess
import sys
import time
from pathlib import Path

try:
    from plyer import notification
except Exception:
    notification = None

AI_TIPS = [
    "Drink a glass of water — it helps concentration.",
    "Keep a bottle nearby and sip regularly.",
    "Try a small glass every 20 minutes for steady hydration.",
    "Add a slice of lemon for flavor and more appeal.",
    "Standing up and drinking can refresh your posture and focus.",
]


def write_pid(pidfile: Path):
    try:
        pidfile.write_text(str(os.getpid()))
    except Exception:
        pass


def remove_pid(pidfile: Path):
    try:
        if pidfile.exists():
            pidfile.unlink()
    except Exception:
        pass


def stop_by_pidfile(pidfile: Path):
    if not pidfile.exists():
        print(f"No pidfile found at {pidfile}")
        return 1
    try:
        pid = int(pidfile.read_text().strip())
    except Exception:
        print("Failed to read pidfile")
        return 1

    # Try to stop the process on Windows using taskkill, fallback to os.kill
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], check=True)
            print(f"Sent termination to PID {pid}")
            return 0
        except subprocess.CalledProcessError:
            print(f"Failed to taskkill PID {pid}")
            return 1
    else:
        try:
            os.kill(pid, signal.SIGTERM)
            print(f"Sent SIGTERM to PID {pid}")
            return 0
        except Exception as e:
            print(f"Failed to kill PID {pid}: {e}")
            return 1


def get_ai_tip(use_openai: bool):
    if use_openai:
        try:
            import openai

            api_key = os.environ.get("OPENAI_API_KEY")
            if not api_key:
                print("OPENAI_API_KEY not set — falling back to local tips")
                return random.choice(AI_TIPS)
            openai.api_key = api_key
            prompt = (
                "Give a short friendly hydration tip in one sentence for a desk worker."
            )
            resp = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=60,
            )
            text = resp.choices[0].message.content.strip()
            return text
        except Exception:
            return random.choice(AI_TIPS)
    else:
        return random.choice(AI_TIPS)


def main():
    parser = argparse.ArgumentParser(description="Drink water reminder with optional AI tips")
    parser.add_argument("--interval", "-i", type=float, default=60, help="Interval in minutes (default: 60)")
    parser.add_argument("--ai", action="store_true", help="Show an AI-generated tip with the notification")
    parser.add_argument(
        "--ai-openai",
        action="store_true",
        help="If set and OPENAI_API_KEY is present, fetch a tip from OpenAI (optional)",
    )
    parser.add_argument("--pidfile", default=None, help="Path to pidfile (default: rc.pid next to script)")
    parser.add_argument("--stop", action="store_true", help="Stop a running daemon using the pidfile")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    pidfile = Path(args.pidfile) if args.pidfile else script_dir / "rc.pid"

    if args.stop:
        code = stop_by_pidfile(pidfile)
        if code == 0:
            # try to remove pidfile
            remove_pid(pidfile)
        sys.exit(code)

    stop_flag = False


    def _signal_handler(signum, frame):
        nonlocal stop_flag
        stop_flag = True


    signal.signal(signal.SIGINT, _signal_handler)
    try:
        signal.signal(signal.SIGTERM, _signal_handler)
    except Exception:
        pass

    write_pid(pidfile)
    print(f"Started drink-water reminder (pid {os.getpid()}); pidfile: {pidfile}")

    try:
        interval_seconds = max(1, args.interval) * 60
        while not stop_flag:
            tip = get_ai_tip(args.ai_openai if args.ai else False) if args.ai else ""
            msg = "You need to drink some water"
            if tip:
                msg = f"{msg} — Tip: {tip}"

            print("Please sip some water!")
            if notification:
                try:
                    notification.notify(title="Please drink some water", message=msg)
                except Exception:
                    print("Notification failed; continuing.")
            else:
                print("(plyer not available — cannot show system notification)")

            # sleep in small increments so we can respond to signals promptly
            slept = 0
            while slept < interval_seconds and not stop_flag:
                time.sleep(1)
                slept += 1

    except KeyboardInterrupt:
        pass
    finally:
        remove_pid(pidfile)
        print("Stopped. pidfile removed.")


if __name__ == "__main__":
    main()