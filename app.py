from flask import Flask

import config
from db import init_default_admin
from routes import auth, dashboard, account, admin, scan

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

init_default_admin()

# Gắn các route (giữ nguyên tên endpoint như login, index, profile... để templates không phải sửa)
auth.init_routes(app)
dashboard.init_routes(app)
account.init_routes(app)
admin.init_routes(app)
scan.init_routes(app)

if __name__ == '__main__':
    app.run(debug=True, port=5000)