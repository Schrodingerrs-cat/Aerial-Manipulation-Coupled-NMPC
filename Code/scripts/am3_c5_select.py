"""Pick the round of a bias-student run with the most clean passes, then the most biased passes (later round on ties), copy its checkpoint to model_best.npz.  Usage: am3_c5_select.py TAG"""
import sys, os, json, shutil
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "am3_ctrlC", sys.argv[1]); L = json.load(open(os.path.join(d, "log.json")))["log"]
b = max(L, key=lambda r: (r["clean_pass"], r["biased_pass"], r["round"])); shutil.copy(os.path.join(d, f"model_r{b['round']:02d}.npz"), os.path.join(d, "model_best.npz")); print("selected round", b["round"], "clean", b["clean_pass"], "biased", b["biased_pass"])
