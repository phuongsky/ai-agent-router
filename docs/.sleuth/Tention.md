# Tình huống
Tôi có dự án ở repo https://github.com/phuongsky/ai-agent-router, tôi muốn skill này có thêm tính năng đồng bộ lên đám mây những file trong folder '/.requirement-router' thì làm như thế nào, và có thể đồng bộ vào ngữ cảnh của các AI Agent như claude, codex, gemini... không hay chỉ có thể đồng bộ vào google account, và làm như thế nào?

# Giải pháp
Tôi kiểm tra nhanh khả năng hiện tại của từng agent trước khi trả lời, vì phần "đồng bộ vào ngữ cảnh" phụ thuộc vào từng sản phẩm.
Không chỉ Google, nhưng cũng không có một "đám mây ngữ cảnh" chung cho mọi agent. Cách đồng bộ phụ thuộc vào loại agent.

Trước hết có một điểm cần kiểm tra. Theo modules.json bạn gửi, phần lớn file requirement nằm ở requirements/<module>/..., chỉ module calendar nằm trong .requirement-router/. Đồng bộ riêng .requirement-router/ sẽ chỉ mang theo modules.json mà thiếu nội dung requirement. Vì vậy phạm vi đồng bộ nên tính từ danh sách file trong modules.json, không phải từ tên thư mục.

Mỗi loại agent nạp ngữ cảnh khác nhau
Agent chạy trong terminal/IDE (Codex, Gemini CLI, Claude Code, Cursor): chúng không có kho cloud để bạn đẩy file vào. Chúng đọc file trong repo: Claude Code đọc CLAUDE.md, Codex CLI đọc AGENTS.md, Gemini CLI đọc GEMINI.md. Codex còn giới hạn tổng dung lượng các file này ở 32 KiB mặc định, nên chỉ nên đưa vào mục lục, không đưa toàn bộ nội dung requirement. 
deployhq
chatgpt
Claude Projects: theo các nguồn tôi tìm thấy, hiện không có API để upload file thẳng vào knowledge của Project trên claude.ai, và đã có yêu cầu mở để bổ sung. Đường đồng bộ tự động hiện có là Google Drive: tài liệu Google Docs thêm vào Project luôn được đồng bộ từ Drive, nhưng chỉ dùng được trong Project riêng tư. 
projects claude
 +3
Gemini Gems: tối đa 10 file, mỗi file 100 MB, và file lấy từ Drive sẽ tự cập nhật khi bạn sửa. 
techwiser
github

Vậy Google Drive là đường duy nhất cho Claude Projects và Gemini Gems tự đồng bộ. Nhưng bản thân việc lưu trữ cloud thì không bị giới hạn ở Google: Dropbox, OneDrive, S3, SFTP đều làm được qua rclone. Ví dụ claude-mirror đồng bộ markdown của dự án sang Google Drive, Dropbox, OneDrive, WebDAV, SFTP. 
pypi

Thiết kế đề xuất cho skill: ba tầng

Tầng 1. Git là nguồn chân lý (nên làm trước).
Commit .requirement-router/ và các thư mục requirements/ vào repo. Cả đội và mọi agent đều thấy cùng một bản, có lịch sử và xử lý xung đột sẵn. Skill của bạn đang cấm tự commit/push, giữ nguyên quy tắc đó. Skill chỉ nhắc người dùng commit khi cần.

Tầng 2. Đồng bộ vào ngữ cảnh agent: arr sync context.
Lệnh này ghi một khối có đánh dấu (ví dụ <!-- arr:begin --> ... <!-- arr:end -->) vào AGENTS.md, chỉ chứa:

danh sách module, đường dẫn file requirement của từng module;
hướng dẫn "tìm requirement bằng arr search trước khi tạo mới".

Lệnh ghi lại được nhiều lần mà không nhân đôi, không đụng phần còn lại của file. Với Claude Code và Gemini CLI, dùng chung bằng cách import hoặc symlink về AGENTS.md. Gemini CLI có thể cấu hình đọc AGENTS.md qua context.fileName trong settings.json. Cách này phủ được Codex, Gemini CLI, Claude Code, Cursor mà không cần cloud.

Tầng 3. Đẩy lên cloud cho người không dùng git (BA, PM): arr export + rclone.

arr export --bundle gộp requirement thành một hoặc vài file. Việc gộp là bắt buộc nếu muốn nạp vào Gems, vì giới hạn 10 file.
Đẩy một chiều (máy → cloud) bằng rclone hoặc API Drive. Với Claude Projects và Gemini, nên đẩy lên Drive rồi gắn từ Drive. Với Claude, hãy lưu dưới dạng Google Docs, vì connector được mô tả là làm việc với Google Docs, Sheets, Slides và PDF. Tôi chưa xác nhận được file .md có đồng bộ trực tiếp hay không.
Vì đây là đẩy một chiều, người sửa trên cloud sẽ không ghi ngược về repo. Muốn hai chiều thì quay lại Tầng 1.

Phương án lớn hơn (chưa khuyên làm ngay): biến arr_search thành MCP server từ xa dùng chung. Hầu hết agent đều kết nối MCP được, nhưng việc này trái với thiết kế "không cần MCP" hiện tại của skill và cần có chỗ lưu trữ, xác thực cho server.

Quy tắc an toàn cần thêm vào SKILL.md
Chỉ chạy đồng bộ khi người dùng yêu cầu rõ, không tự chạy.
Luôn --dry-run trước, liệt kê file sẽ được đẩy, hỏi xác nhận rồi mới đẩy.
Chỉ đẩy các file nằm trong modules.json và .requirement-router/. Loại .env* và khóa.
Yêu cầu phần mềm thường chứa thông tin kinh doanh nhạy cảm. Cảnh báo người dùng trước khi đưa lên cloud hay dịch vụ AI, nhất là với tài khoản công ty.
Vẫn không tự commit hay push.
Cần bạn chọn để tôi làm tiếp

Tôi có thể soạn tiếp phần SKILL.md, tài liệu và spec CLI cho sync context, export, và hướng dẫn rclone (giống phần quét module trước, còn phần code vẫn cần repo được liên kết). Bạn chọn giúp:

Người dùng chính là dev dùng git: làm Tầng 1 + 2, bỏ Tầng 3 cho gọn.
Có người không dùng git (BA, PM, khách hàng): làm cả ba tầng, và cần biết bạn dùng Google Drive hay dịch vụ khác.

Tôi khuyên bắt đầu với Tầng 1 + 2 vì đây là phần đúng với cách Codex, Gemini CLI, Claude Code đang đọc ngữ cảnh. Tầng 3 chỉ thêm khi thực sự có người dùng không dùng git.
Tôi sẽ cập nhật bộ file: thêm phần chia sẻ qua Git và đồng bộ ngữ cảnh agent vào SKILL.md, viết hướng dẫn riêng, và bổ sung spec CLI.

Bộ file đã cập nhật xong với Tầng 1 (Git) và Tầng 2 (ngữ cảnh agent), không có phần cloud. Hai lệnh CLI mới (arr sync status, arr sync context) mới ở dạng spec, chưa có mã Python vì tôi chưa đọc được repo. SKILL.md đã được rà soát đánh số và liên kết, nhưng cả bộ chưa được chạy thử trên agent nào.

Những gì có trong bộ file

SKILL.md: thêm mục 4 "Share with the Team and Other Agents", mục Safety chuyển thành mục 5. Git chỉ chạy lệnh đọc (status, diff --stat, check-ignore) và không có upload cloud. Sau khi save thành công, skill chỉ gợi ý người dùng commit, không tự commit.
references/context-sync.md (mới): quy trình Git, mẫu khối quản lý trong AGENTS.md, và quy tắc khi nào chạy.
references/cli-reference-additions.md: spec hai lệnh mới.
arr sync status chỉ đọc: liệt kê file kèm trạng thái Git, ID bị trùng, khối context đã cũ hay chưa.
arr sync context ghi khối giữa hai dấu <!-- arr:begin v1 --> và <!-- arr:end --> trong AGENTS.md. Khối chỉ chứa mục lục module, không chứa nội dung requirement, và đầu ra cố định (không có dấu thời gian) nên diff Git sạch.
references/module-discovery.md: giữ nguyên từ lần trước.

Cách đồng bộ vào từng agent

Codex đọc AGENTS.md.
Claude Code và Gemini CLI dùng chung khối đó bằng cách nhập @AGENTS.md vào CLAUDE.md và GEMINI.md. Tôi thấy tài liệu nói cả hai hỗ trợ cú pháp import này, nhưng chưa test trên bản thực. Nếu một bản nào không đọc, chạy lại với --inline để ghi nguyên khối.
Khối được giữ dưới 2 KiB vì Codex mặc định chỉ đọc tới 32 KiB các file hướng dẫn.

Điểm bạn cần lưu ý

ID trùng giữa các nhánh. ID tuần tự theo module (ví dụ REQ-RPT-0003), nên hai dev ở hai nhánh có thể cùng tạo ID kế tiếp. Skill nhắc pull trước khi lưu, và sync status báo ID trùng sau khi merge. Skill không tự đánh số lại mà hỏi người dùng. Nếu muốn tránh hẳn, cần đổi cách sinh ID (thêm hậu tố ngẫu nhiên), nhưng đó là thay đổi lớn hơn.
Mẫu ID trong spec là giả định. Phần phát hiện trùng đang dò theo mẫu REQ-<MÃ>-<SỐ>. Bạn cần chỉnh theo định dạng thật mà arr save đang ghi vào file Markdown.
Phạm vi file. Danh sách file chia sẻ lấy từ modules.json chứ không phải từ cả thư mục .requirement-router/, vì phần lớn file requirement nằm ở requirements/.

Khi bạn liên kết GitHub, tôi sẽ viết mã hai lệnh sync cùng scan và add-modules từ lần trước, kèm test, theo đúng cấu trúc mã hiện có.
