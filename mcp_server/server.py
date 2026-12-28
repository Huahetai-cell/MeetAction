from mcp.server.fastmcp import FastMCP

from db.database import init
from services.conflicts import check_conflicts
from services.export import export_report
from services.statistics import get_statistics
from services.tasks import (
    list_tasks,
    preview_meeting,
    save_meeting,
    undo_edit,
    update_task,
)

server = FastMCP("MeetAction", log_level="ERROR")
for tool in (
    preview_meeting,
    save_meeting,
    list_tasks,
    update_task,
    get_statistics,
    check_conflicts,
    export_report,
    undo_edit,
):
    server.tool()(tool)

if __name__ == "__main__":
    init()
    server.run(transport="stdio")
