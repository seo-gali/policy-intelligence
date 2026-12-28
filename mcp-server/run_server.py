"""설치 없이 실행용: python run_server.py  (Claude Desktop 설정에서 이 파일 경로를 가리키면 됩니다)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from terms_rights_mcp.server import main  # noqa: E402

main()
