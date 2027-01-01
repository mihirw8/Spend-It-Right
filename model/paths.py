"""Where data lives and where the serving package is. Set SPENDRIGHT_DATA to keep the download elsewhere."""
import os,sys
HERE=os.path.dirname(os.path.abspath(__file__)); ENGINE=os.path.join(HERE,'..','engine'); DATA=os.path.join(os.environ.get('SPENDRIGHT_DATA',os.path.join(HERE,'data')),'')
if ENGINE not in sys.path: sys.path.insert(0,ENGINE)
