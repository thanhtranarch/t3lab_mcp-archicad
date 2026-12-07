# T3Lab Archicad MCP — Claude và các AI app làm việc với Archicad

MCP server (cùng họ với [T3Lab Revit MCP](https://github.com/thanhtranarch/t3lab_mcp-revit),
[T3Lab CAD MCP](https://github.com/thanhtranarch/t3lab_mcp-cad) và
[T3Lab SketchUp MCP](https://github.com/thanhtranarch/t3lab_mcp-sketchup)) cho phép Claude Desktop / Claude Code / ChatGPT /
Cursor / Copilot làm việc với **project đang mở trong Archicad**.

Khác ba MCP kia, **không có add-in riêng**: Archicad 25+ có sẵn **JSON API** (HTTP 127.0.0.1:19723–19743), và add-on
**[Tapir](https://github.com/ENZYME-APD/tapir-archicad-automation)** mở rộng thêm lệnh (selection, di chuyển, xoá, tạo cột / sàn,
publish...). Bridge gọi thẳng các lệnh đó. Tool đánh dấu **[Tapir]** cần Tapir; thiếu Tapir thì trả `tapir_missing` kèm hướng dẫn cài,
các tool còn lại vẫn chạy. Đơn vị: **mm** (API của Archicad dùng mét — bridge tự đổi). Element gọi bằng **GUID**.

Tham khảo trước khi làm: [tapir-archicad-mcp](https://pypi.org/project/tapir-archicad-mcp/),
[archicad-mcp](https://pypi.org/project/archicad-mcp/) (cùng hướng JSON API + Tapir; không dùng code của họ).

## Tools

| Tool | Loại | Mô tả |
|---|---|---|
| `get_status` | đọc | Archicad version, the open project, whether Tapir is installed, the selection count. Start here. |
| `query_elements` | đọc | Elements of the project by type (Wall, Slab, Zone, Door...; omit for all) with optional property values. detail=count first on big projects. |
| `get_selection` | đọc | The elements the user has selected (GUIDs and types). [Tapir] |
| `list_properties` | đọc | Property names (built-in and user-defined) for get / set_property_values. |
| `get_property_values` | đọc | Property values of elements (GUIDs) by property name. |
| `set_property_values` | ghi | Write property values: rows of {guid, property, value}. Values are text, numbers or true/false as the property expects. |
| `get_bounding_boxes` | đọc | 3D bounding boxes of elements in mm (min / max x, y, z). |
| `get_classifications` | đọc | Classification systems of the project, and the classification of elements (GUIDs). |
| `navigator_tree` | đọc | The Navigator: project map (stories, sections...), view map, layout book or publisher sets. |
| `list_stories` | đọc | Stories: index, name, level in mm. [Tapir] |
| `list_hotlinks` | đọc | Hotlinked modules and the files they come from (files Archicad reads in the background). [Tapir] |
| `select_elements` | đọc | Add elements to or remove them from the user's selection. [Tapir] |
| `highlight_elements` | đọc | Show elements in a colour on screen (no model change); empty list clears. [Tapir] |
| `move_elements` | ghi | Move (or copy) elements by a vector in mm. [Tapir] |
| `delete_elements` | ghi | Delete elements (GUIDs). One undo step in Archicad. [Tapir] |
| `create_columns` | ghi | Columns at points [x, y, z] mm, with the default column settings. [Tapir] |
| `create_slabs` | ghi | Slabs from polygons [[x, y], ...] mm at level mm, with the default slab settings. [Tapir] |
| `publish_set` | ghi | Run a publisher set (PDF, DWG, IFC... as it is set up in Archicad). Writes files. [Tapir] |
| `set_classifications` | ghi | Classify elements (writes or overwrites): rows of {guid, system (name, from get_classifications), item (the item id like Wall or a 2.1.3 code, or its name)}. |
| `list_layers` | đọc | Layers: name, hidden, locked, wireframe, intersection group, attribute index. |
| `get_element_details` | đọc | Details of elements: type, story (floor index), layer, draw order and the type's own data (wall begin / end, height...; metres become mm). [Tapir] |
| `set_element_details` | ghi | Change elements' story (floor_index), layer (layer: name from list_layers) or draw order (draw_index 1-8): rows of {guid, floor_index?, layer?, draw_index?}. Overwrites what is given, keeps the rest. [Tapir] |
| `archicad_command` | ghi | Run any Archicad JSON API command (API.*) or Tapir command (tapir=true) with its parameters. Prefer the dedicated tools. |
| `t3lab_narrate` | đọc | Tell the user what you are doing: goal + tasks first, then step=N, done=true at the end. Shown on the T3Lab Agent Bar; changes nothing. |
| `agent_cursors` | ghi | The T3Lab Agent Bar for Archicad: status, on (open the bar), pause (refuse AI changes). Only the user resumes. |

| `list_archicad_instances` | đọc | Các Archicad đang chạy (port, version, Tapir). |
| `switch_archicad_instance` | ghi | Chuyển các call sau sang Archicad khác. |

## Cài đặt

```powershell
git clone https://github.com/thanhtranarch/t3lab_mcp-archicad
powershell -ExecutionPolicy Bypass -File t3lab_mcp-archicad\scripts\install.ps1
```

Chép bridge vào `%APPDATA%\T3LabArchicad\` và đăng ký server `t3lab-archicad-mcp` cho các AI app tìm thấy. Cài Tapir từ trang
release của nó (khuyến nghị). Kiểm tra: `python -I %APPDATA%\T3LabArchicad\bridge.py status`.

**Chưa kiểm chứng trong Archicad thật** — test chạy với Archicad giả lập (`tests/mock_archicad.py`). Tên lệnh / tham số Tapir
lấy theo tài liệu Tapir và có thể khác giữa các phiên bản Tapir: `archicad_command` gọi được mọi lệnh khi cần.

## Nhiều AI app, Pause, Agent Bar

- **Slot Archicad:** mọi bridge trên máy dùng chung một khoá (`%APPDATA%\T3LabArchicad\slot.lock`). Call không lấy được slot trong
  `--queue-wait` (mặc định 45 s; lane `auto` tối đa 10 s) trả `archicad_busy`, kèm ai đang giữ — **không chạy muộn**.
- **Pause:** Archicad không có thanh riêng trong app, nên Pause / Resume nằm trên **T3Lab Agent Bar**
  (`python -I %APPDATA%\T3LabArchicad\bridge.py bar`). Khi pause, tool ghi trả `paused_by_user`, tool đọc vẫn chạy.
- **T3Lab Agent Bar:** một cửa sổ cuộn qua **mọi action và mọi file** (publish folder, hotlink...) của mọi T3Lab MCP
  (Revit, AutoCAD, SketchUp, Archicad), lọc theo app. `t3lab_narrate` ghi goal / tasks vào cùng nguồn. Thiết kế: `docs/agent-cursors-ui.md`.

Tuỳ chọn bridge: `--agent`, `--tier` (read / trusted / experimental), `--deny`, `--lane`, `--queue-wait`, `--audit`
(biến môi trường `T3LABARCHICAD_*`). CLI: `status`, `tools`, `help`, `call`, `cursors`, `bar`, `connect`, `verify`.

## MCP Settings

Một cửa sổ nhỏ, bản gọn của MCP Control trong T3Lab Lite, giống hệt nhau ở 5 T3Lab MCP (`bridge/t3lab_mcp_settings.py`).
Mở bằng T3Lab Agent Bar (`bridge.py bar`) (nút **Settings**), hoặc `python -I "%APPDATA%\T3LabArchicad\bridge.py" settings`.

| Tab | Việc |
|---|---|
| **Connect** | *Connect all AI apps* · *Check* · *Remove* (chạy `bridge.py connect`, kết quả hiện ngay trong cửa sổ) · đoạn JSON `mcpServers` + *Copy* cho AI app khác |
| **Settings** | AI được làm gì: *Read only* / *Change* / *Everything* (= `--tier` read · trusted · experimental) · tool bị chặn (`--deny`) · thời gian chờ lượt tối đa (`--queue-wait`) · audit log · Pause AI trong Archicad (file `paused`) |

Lưu ở `%APPDATA%\T3LabArchicad\settings.json`, áp cho **mọi** AI app dùng Archicad từ lệnh gọi kế tiếp (không cần restart AI app).
Cờ `--tier` / `--deny` hoặc biến `T3LABARCHICAD_*` trong config của một AI app vẫn thắng cho app đó. Không có tool MCP nào đổi
được cài đặt này: chỉ người dùng (cửa sổ hoặc `bridge.py settings set tier=read deny=a,b queue_wait_s=60 audit=off`).
Python nhúng (embeddable) không có tkinter: khi đó cửa sổ mở `settings.json` trong Notepad.

## Kiểm thử

```bash
python -I tests/smoke_bridge.py
python -I tests/test_register.py
python -I tests/test_settings.py
python -I scripts/gen_tools_snapshot.py --check
```

## Lịch sử

| Version | Nội dung |
|---|---|
| 1.0.0 | Bản đầu: 25 tool trên JSON API + Tapir, slot dùng chung, Pause qua T3Lab Agent Bar. Version chung 1.0.0 cho mọi T3Lab MCP (Revit, CAD, SketchUp, Archicad, Tekla). |
