import os, tempfile, unittest
import psutil
from src.memory.remote import MemoryLink, RemoteMemoryService


class MemoryReconnectTest(unittest.TestCase):
    def test_server_killed_then_call_recovers(self):
        # demo 28/11: mcp-memory chết → mọi lượt lỗi "Connection closed" cho tới khi khởi động lại server
        link = MemoryLink("stdio")
        self.addCleanup(link.close)
        db = os.path.join(tempfile.mkdtemp(), "m.db")
        mem = RemoteMemoryService(db_path=db, transport="stdio", link=link)
        brief = mem.as_caller("CallBriefBuilder")
        self.assertEqual(brief.get_episodes("CUST-X"), [])
        for c in psutil.Process().children(recursive=True):
            if "memory_server" in " ".join(c.cmdline()):
                c.kill()
        self.assertEqual(brief.get_episodes("CUST-X"), [])
        self.assertEqual(link.gen, 1)


if __name__ == "__main__":
    unittest.main()
