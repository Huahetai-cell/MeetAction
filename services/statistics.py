from db.database import snapshot


def statistics(m, tasks):
    counts = {name: 0 for name in m["members"]}
    done = 0
    for t in tasks:
        person = t["assignee"] or "待分配"
        counts.setdefault(person, 0)
        if t["status"] == "done":
            done += 1
        else:
            counts[person] += 1
    return {
        "total": len(tasks),
        "done": done,
        "percent": round(done * 100 / max(1, len(tasks))),
        "remaining": counts,
    }


def get_statistics(meeting_id: int) -> dict:
    """统计任务总数、完成率和每人未完成数量。"""
    return statistics(*snapshot(meeting_id))
