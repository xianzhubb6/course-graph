# -*- coding: utf-8 -*-
"""Parse 南昌工学院.ics -> graph database dataset (nodes/links) for the demo site."""
import re, json, os
from datetime import datetime, timedelta, timezone

ICS = r"C:\Users\华硕\Documents\xwechat_files\wxid_mheo4r7suwzm22_cf1b\msg\file\2026-12\南昌工学院.ics"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "data.js")
CST = timezone(timedelta(hours=8))

raw = open(ICS, encoding="utf-8-sig").read().replace("\r\n", "\n").replace("\n ", "")
blocks = re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", raw, re.S)

def parse_dt(value):
    value = value.strip()
    m = re.match(r"(\d{8})T(\d{6})", value)
    if not m:
        return None
    return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(tzinfo=CST)

events = []
for b in blocks:
    d = {}
    for line in b.strip().split("\n"):
        if ":" in line:
            k, v = line.split(":", 1)
            d.setdefault(k.split(";")[0], v)
    start = parse_dt(d.get("DTSTART", ""))
    end = parse_dt(d.get("DTEND", ""))
    until = None
    m = re.search(r"UNTIL=(\d{8}T\d{6}Z?)", d.get("RRULE", ""))
    if m:
        until = parse_dt(m.group(1).replace("Z", ""))
    loc = d.get("LOCATION", "")
    mm = re.match(r"^(?P<campus>\S+)\s+(?P<room>\S+)\s+(?P<teacher>[^(]+)\((?P<title>[^)]*)\)", loc)
    desc = d.get("DESCRIPTION", "").replace("\\n", "\n")
    periods = ""
    mp = re.search(r"第\s*(\d+)\s*-\s*(\d+)\s*节", desc)
    if mp:
        periods = "第%s-%s节" % (mp.group(1), mp.group(2))
    events.append(dict(
        name=d.get("SUMMARY", "").strip(),
        start=start, end=end, until=until,
        campus=mm.group("campus") if mm else "",
        room=mm.group("room") if mm else "",
        teacher=mm.group("teacher").strip() if mm else "",
        title=mm.group("title").strip() if mm else "",
        periods=periods,
    ))

term_start = min(e["start"] for e in events).replace(hour=0, minute=0, second=0)
# Monday of that week
term_start -= timedelta(days=term_start.weekday())

def week_of(dt):
    return (dt.date() - term_start.date()).days // 7 + 1

for e in events:
    weeks, cur, guard = set(), e["start"], 0
    while cur is not None and guard < 60:
        guard += 1
        weeks.add(week_of(cur))
        nxt = cur + timedelta(days=7)
        if e["until"] and nxt > e["until"]:
            break
        if not e["until"]:
            break
        cur = nxt
    e["weeks"] = sorted(weeks)

# ---- merge events into teaching slots -------------------------------------
def compress(weeks):
    weeks = sorted(set(weeks))
    out, i = [], 0
    while i < len(weeks):
        j = i
        while j + 1 < len(weeks) and weeks[j + 1] == weeks[j] + 1:
            j += 1
        out.append("第%d周" % weeks[i] if i == j else "第%d-%d周" % (weeks[i], weeks[j]))
        i = j + 1
    return "、".join(out)

WD = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
slots = {}
for e in events:
    key = (e["name"], e["start"].weekday(), e["periods"], e["campus"], e["room"], e["teacher"])
    s = slots.setdefault(key, dict(
        course=e["name"], weekday=e["start"].weekday(), periods=e["periods"],
        campus=e["campus"], room=e["room"], teacher=e["teacher"], title=e["title"],
        time_range="%s-%s" % (e["start"].strftime("%H:%M"), e["end"].strftime("%H:%M")),
        weeks=set(),
    ))
    s["weeks"].update(e["weeks"])

# ---- classes (source data has no class field: derived, labelled as 示例) ----
MAJOR = {
    "虚拟现实引擎I": ("虚拟现实技术", "2023", 1),
    "VR模型建模技术II": ("虚拟现实技术", "2023", 1),
    "数字绘画": ("数字媒体艺术", "2023", 2),
    "影视特效与合成": ("数字媒体艺术", "2023", 2),
    "数据库原理与技术": ("计算机科学与技术", "2023", 1),
    "数据库技术实验": ("软件工程", "2023", 2),
    "Python语言程序设计": ("软件工程", "2023", 1),
    "建筑法规": ("土木工程", "2023", 1),
    "习近平新时代中国特色社会主义思想概论": ("公共课", "2023", 0),
    "大学体育Ⅴ": ("公共课", "2023", 0),
}

courses, teachers, rooms, classes, times = {}, {}, {}, {}, {}
for key in slots:
    s = slots[key]
    courses.setdefault(s["course"], []).append(s)
    if s["teacher"]:
        teachers[s["teacher"]] = s["title"]
    rooms[(s["campus"], s["room"])] = True

course_list = sorted(courses.items(), key=lambda kv: min(x["weekday"] for x in kv[1]))
nodes, links = [], []
def add_node(nid, label, props):
    nodes.append(dict(id=nid, label=label, **props))

course_nodes = []
def period_count(p):
    m = re.match(r"第(\d+)-(\d+)节", p or "")
    return (int(m.group(2)) - int(m.group(1)) + 1) if m else 2

for idx, (cname, ss) in enumerate(course_list, 1):
    code = "C%03d" % idx
    cid = "course:" + code
    course_nodes.append(cid)
    hours = sum(len(x["weeks"]) * period_count(x["periods"]) for x in ss)
    add_node(cid, "Course", dict(code=code, name=cname,
                                 credit=(2 if ("概论" in cname or "体育" in cname) else 4),
                                 hours=hours))

teacher_ids, room_ids, class_ids, time_ids = {}, {}, {}, {}

for (cname, ss) in course_list:
    cid = "course:" + [n["code"] for n in nodes if n["label"] == "Course" and n["name"] == cname][0]
    tnames = sorted({x["teacher"] for x in ss if x["teacher"]})
    for t in tnames:
        tid = "teacher:" + t
        if tid not in teacher_ids:
            teacher_ids[tid] = True
            add_node(tid, "Teacher", dict(name=t, title=teachers.get(t, ""), role="主讲"))
    for s in ss:
        rid = "room:%s|%s" % (s["campus"], s["room"])
        if rid not in room_ids:
            room_ids[rid] = True
            add_node(rid, "Classroom", dict(name=s["campus"] + " " + s["room"],
                                            campus=s["campus"], room=s["room"]))
        label = "%s %s %s" % (WD[s["weekday"]], s["periods"], s["time_range"])
        tid2 = "time:%s|%s|%s" % (s["weekday"], s["periods"], s["time_range"])
        if tid2 not in time_ids:
            time_ids[tid2] = True
            add_node(tid2, "TimeSlot", dict(name=label, weekday=WD[s["weekday"]],
                                            periods=s["periods"], time=s["time_range"]))
        links.append(dict(source=cid, target=tid2, type="SCHEDULED_AT", weeks=compress(s["weeks"])))
        links.append(dict(source=cid, target=rid, type="HELD_IN", weeks=compress(s["weeks"])))

    for t in tnames:
        links.append(dict(source=cid, target="teacher:" + t, type="TAUGHT_BY", weeks=""))

    major, grade, num = MAJOR.get(cname, ("计算机类", "2023", 1))
    cname_cls = (major + grade + "级1班") if major != "公共课" else "2023级全体"
    cls_id = "class:" + cname_cls
    if cls_id not in class_ids:
        class_ids[cls_id] = True
        add_node(cls_id, "Class", dict(name=cname_cls, major=major, grade=grade,
                                        size=(48 if major != "公共课" else 120)))
    links.append(dict(source=cls_id, target=cid, type="ENROLLS_IN", weeks=""))

meta = dict(
    title="南昌工学院 · 课程图形数据库",
    term="2026-2027 学年第一学期",
    termStart=term_start.strftime("%Y-%m-%d"),
    source="南昌工学院.ics（WakeUpSchedule 导出，32 条课表事件）",
    counts=dict(courses=len(course_nodes), teachers=len(teacher_ids),
                rooms=len(room_ids), classes=len(class_ids), times=len(time_ids)),
)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    f.write("window.GRAPH = ")
    json.dump(dict(nodes=nodes, links=links, meta=meta), f, ensure_ascii=False, indent=1)
    f.write(";\n")

print(json.dumps(meta, ensure_ascii=False, indent=1))
print("nodes", len(nodes), "links", len(links))
