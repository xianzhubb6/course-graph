# 课程图形数据库（南昌工学院）

一个可直接在浏览器打开的课程知识图谱演示站：**节点/关系可视化 + Cypher 风格查询**。

数据来自 `南昌工学院.ics`（WakeUpSchedule 导出的 32 条课表事件），自动解析为图数据库数据集。

## 图模型

节点标签（5 类，54 个节点）

| 标签 | 含义 | 主要属性 |
|---|---|---|
| `:Course` | 课程 | `code`（课程编号 C001–C010）、`name`、`credit`、`hours` |
| `:Teacher` | 教师 | `name`、`title`（职称）、`role` |
| `:Classroom` | 教室 | `name`、`campus`（校区）、`room` |
| `:Class` | 班级 | `name`、`major`、`grade`、`size` |
| `:TimeSlot` | 上课时间 | `name`、`weekday`、`periods`（节次）、`time` |

关系类型（4 类，68 条关系）

```
(:Course)-[:TAUGHT_BY]->(:Teacher)
(:Course)-[:HELD_IN {weeks}]->(:Classroom)
(:Course)-[:SCHEDULED_AT {weeks}]->(:TimeSlot)
(:Class)-[:ENROLLS_IN]->(:Course)
```

`weeks` 记录该门课在此教室/时间段上课的周次（如「第1-2周、第5-8周」）。

## 查询示例

```cypher
MATCH (c:Course)-[:TAUGHT_BY]->(t:Teacher)
RETURN c.code AS 课程编号, c.name AS 课程名, t.name AS 任课老师 LIMIT 20
```

```cypher
MATCH (t:Teacher {name:"徐洪伟"})<-[:TAUGHT_BY]-(c:Course)
RETURN c.name AS 课程, t.name AS 教师
```

```cypher
MATCH (c1:Course)-[:SCHEDULED_AT]->(ts:TimeSlot)<-[:SCHEDULED_AT]-(c2:Course)
WHERE c1.code < c2.code
RETURN ts.name AS 时间段, c1.name AS A, c2.name AS B
```

支持语法：`MATCH` / `WHERE` / `RETURN` / `ORDER BY` / `LIMIT`，节点模式
`(v:Label {prop:"value"})`，关系模式 `-[:TYPE]->`、`<-[:TYPE]-`、`-[:TYPE]-`（无向），
多跳路径，`= <> > < >= <= CONTAINS STARTS WITH ENDS WITH AND OR`，`count(*)`。

## 目录

```
index.html        单页应用（无外部依赖，离线可开）
assets/data.js    由图数据生成的 nodes / links
build_data.py     从 .ics 生成 data.js
```

## 本地运行

直接双击 `index.html` 即可；或在目录内起任意静态服务器。

## 数据说明

- 课程编号按首次上课顺序自动编码，源文件本身不含课程编号。
- 源文件不含「班级」字段，`:Class` 节点按课程所属专业与年级派生，仅用于演示图模式。
