"""Does this machine have everything the analysis needs?

Run by the launcher at the end of the first-time setup, on either system.
Exits non-zero, with a plain-language reason, if anything is missing.
"""
import platform
import sys

print(f"      system    {platform.system()} {platform.release()} "
      f"({platform.machine()})")
print(f"      Python    {sys.version.split()[0]}")

missing = []
for name, label in (("tkinter", "the window toolkit"),
                    ("cv2", "OpenCV, which reads the videos"),
                    ("mediapipe", "MediaPipe, which finds the eyes"),
                    ("numpy", "NumPy"),
                    ("pandas", "pandas"),
                    ("scipy", "SciPy"),
                    ("matplotlib", "matplotlib, which draws the traces"),
                    ("PIL", "Pillow, which scales the pictures")):
    try:
        mod = __import__(name)
        version = getattr(mod, "__version__", "")
        if name in ("mediapipe", "cv2", "numpy"):
            print(f"      {name:<10}{version}")
    except Exception as e:
        missing.append(f"{label} ({name}): {type(e).__name__}")

if missing:
    print()
    print("      The following could not be loaded:")
    for m in missing:
        print(f"        - {m}")
    sys.exit(1)

# tkinter importing is not the same as tkinter working: on a machine with no
# display the window toolkit fails only when a window is actually created
try:
    import tkinter
    _root = tkinter.Tk()
    _root.withdraw()
    _root.destroy()
except Exception as e:
    print()
    print(f"      A window could not be opened: {type(e).__name__}: {e}")
    sys.exit(1)

print("      OK")
