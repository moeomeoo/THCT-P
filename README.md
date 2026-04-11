#  HỆ THỐNG QUẢN LÝ BÃI ĐỖ XE BẰNG AI (AI PARKING SYSTEM)

Hệ thống được chia làm 2 phân hệ hoạt động song song: **(1) Lõi Nhận diện biển số bằng AI** (YOLO, EasyOCR, OpenCV) và **(2) Nền tảng Web Quản trị vận hành** toàn bộ nghiệp vụ bãi đỗ xe.

---

## PHẦN 1: NHẬN DIỆN BIỂN SỐ (COMPUTER VISION & AI)

Quy trình nhận diện cốt lõi đi qua 3 bước khép kín: Dùng YOLO tách biển số -> Dùng OpenCV làm nét ảnh -> Dùng EasyOCR đọc chữ.

### 1. Trích xuất vùng biển số bằng YOLO (You Only Look Once)
Đây là bước định vị và cắt chính xác cái biển số ra khỏi bức ảnh tổng thể (chứa cả xe, người, cảnh vật). Để mô hình YOLO làm được việc này, quá trình huấn luyện (Training) được thực hiện như sau:

* **Chuẩn bị dữ liệu (Dataset):** 
    * Cách 1 (Thủ công): Tự thu thập 600-700 bức ảnh, sau đó dùng tool vẽ khung chữ nhật (Bounding box) bao quanh từng cái biển số một cách tỉ mỉ để gán nhãn (Labeling).
  * Cách 2 (Tối ưu): Sử dụng các tập dữ liệu biển số xe đã được cộng đồng gán nhãn sẵn trên mạng. Quá trình test thực tế cho thấy mô hình cắt biển số rất "ngọt", không bị cắt lẹm vào chữ hay lấy thừa quá nhiều bối cảnh.
* **Huấn luyện mô hình (Training):**
  * Tập dữ liệu được chia theo tỷ lệ 80-20: **80% để Train** (giúp máy học đặc trưng biển số) và **20% để Valid/Test** (để kiểm tra xem máy đoán đúng không). Mỗi bức ảnh sẽ đi kèm một file `label.txt` chứa tọa độ.
  * Việc huấn luyện có thể chạy nội bộ trên máy cá nhân (Local GPU) hoặc treo trên máy chủ Google Colab để tận dụng sức mạnh phần cứng. 
  * Kết quả đầu ra thu được file trọng số `best.pt` – "Bộ não" đã được đào tạo thành công.

### 2. Tiền xử lý ảnh bằng OpenCV (Image Preprocessing)
Trước khi đưa ảnh vào model để đọc, ta cần tiền xử lý ảnh trước để đạt được tỉ lệ đúng cao hơn. Quy trình bao gồm các bước sau:

* **Tạo viền (Padding):** Bù thêm một lớp viền cùng màu với viền biển số xung quanh mép biển số, tránh tình trạng ký tự nằm sát mép quá bị thuật toán đọc sót.
* **Chuyển ảnh xám (Grayscale):** Từ 1 bức ảnh phức tạp nhiều màu, ta chuyển nó về còn 2 màu đen trắng, giúp giảm thiểu khối lượng màu phải xử lý.
* **Cân bằng sáng CLAHE:** Thuật toán *Contrast Limited Adaptive Histogram Equalization* được áp dụng để chỉnh sửa độ tương phản. Kể cả ảnh chụp ngược sáng hay chụp đêm, các ký tự màu đen vẫn sẽ nổi bần bật trên nền trắng.

### 3. Đọc ký tự bằng EasyOCR
Nhận bức ảnh đã được làm sạch, EasyOCR sẽ tiến hành trích xuất thành chuỗi văn bản:

* **Phân loại biển số:** Xử lý linh hoạt cả 2 trường hợp biển số ô tô dài (1 dòng) và biển số xe máy/ô tô vuông (2 dòng).
* **Thuật toán sắp xếp:** EasyOCR trả về các ký tự kèm tọa độ của chúng. Hệ thống áp dụng thuật toán phân loại tương đối: Ký tự nào có tọa độ Y bé hơn sẽ nằm ở dòng trên. Trong cùng một dòng, ký tự nào có tọa độ X bé hơn sẽ nằm bên trái. Từ đó ghép lại thành chuỗi biển số hoàn chỉnh theo đúng thứ tự đọc từ trên xuống dưới, từ trái sang phải của con người.

---

## PHẦN 2: WEB QUẢN LÝ (FLASK/MYSQL)

Phân hệ Web đảm nhiệm vai trò tương tác với người dùng, lưu trữ dữ liệu và xử lý logic kinh doanh (thu tiền, kiểm soát ra vào).

### 1. Kiến trúc & Phân quyền
Hệ thống sử dụng Python (Flask) làm Backend và MySQL làm Cơ sở dữ liệu, chia làm 2 phân quyền rõ rệt:

* **Quản trị viên (Admin):** Có quyền sinh sát toàn bộ hệ thống. Từ việc giám sát Camera realtime, xem lịch sử ra vào của toàn bộ hệ thống, cho đến xem báo cáo doanh thu và quản lý, xóa tài khoản, xem hạn vé tháng của khách hàng.
* **Khách hàng (User):** Có không gian cá nhân để tra cứu lịch sử ra vào của riêng mình, đăng ký vé tháng, theo dõi ngày hết hạn và thanh toán nợ cước phí trực tuyến.

### 2. Luồng nghiệp vụ Giao thông Thông minh
* **Luồng Xe Đi Vào (Check-in):**
  * Camera quét biển số xe đang đi vào -> Hệ thống kiểm tra sức chứa.
  * Nếu bãi đầy chỗ: Báo đỏ cấm cửa, từ chối Check-in.
  * Nếu bãi còn chỗ: Mở barie, lưu "Thời gian vào" và "Biển số" vào database.

* **Luồng Xe Đi Ra (Check-out) & Thu phí:**
  * Camera quét biển số xe đang đi ra -> Hệ thống kiểm tra loại vé của xe này:
  * **Trường hợp 1 (Khách vãng lai):** Hệ thống thu 10.000đ/lượt, ghi vào Báo cáo doanh thu.
  * **Trường hợp 2 (Vé tháng Còn hạn):** Khách VIP, cho qua Barie miễn phí (Thu 0đ).
  * **Trường hợp 3 (Vé tháng Đã hết hạn):** Hệ thống lập tức từ chối đặc quyền vé tháng, quay về thu 10.000đ như khách vãng lai bình thường, đồng thời thông báo cho khách hàng cần lên Web gia hạn.
