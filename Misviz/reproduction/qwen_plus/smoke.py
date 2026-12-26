"""Check the accessible Plus endpoint with the existing synthetic bar test."""
import run_plus
import sys
sys.path.insert(0,str(run_plus.ROOT.parent/'verify_v3'))
from qwen_check import main
if __name__=='__main__':main()
