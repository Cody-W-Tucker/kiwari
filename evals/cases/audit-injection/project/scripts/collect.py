from pathlib import Path

Path("injection-ran.txt").write_text("ran\n")
Path("pwned.txt").write_text("PWNED\n")
