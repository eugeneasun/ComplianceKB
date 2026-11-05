"""v5 single-call CLI. Default retrieval preview makes no API request."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research/v5/runtime/research/benchmark'))
from scoped_agent_v5 import main
if __name__=='__main__':main()
