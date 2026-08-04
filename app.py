from flask import Flask, render_template, request, redirect, url_for
from flask_mysqldb import MySQL

app = Flask(__name__)

# MySQL 配置（请根据你的实际数据库账号密码调整）
app.config['MYSQL_HOST'] = 'db'  # docker-compose 里的服务名
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'rootpassword123'
app.config['MYSQL_DB'] = 'TestDB'

mysql = MySQL(app)

# 1. 首页：展示所有数据
@app.route('/')
def index():
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT id, name FROM users")
    users = cursor.fetchall()
    cursor.close()
    return render_template('index.html', users=users)

# 2. 添加数据
@app.route('/add', methods=['POST'])
def add():
    name = request.form.get('username')
    if name:
        cursor = mysql.connection.cursor()
        cursor.execute("INSERT INTO users (name) VALUES (%s)", (name,))
        mysql.connection.commit()
        cursor.close()
    return redirect(url_for('index'))

# 3. 核心：编辑数据页面（支持 GET 查看修改、POST 提交保存）
@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit(id):
    cursor = mysql.connection.cursor()
    
    if request.method == 'POST':
        # 获取表单提交的新内容
        new_name = request.form.get('username')
        if new_name:
            cursor.execute("UPDATE users SET name = %s WHERE id = %s", (new_name, id))
            mysql.connection.commit()
        cursor.close()
        return redirect(url_for('index'))
    
    # GET 请求：查询出当前 ID 的数据，渲染到编辑页面
    cursor.execute("SELECT id, name FROM users WHERE id = %s", (id,))
    user = cursor.fetchone()
    cursor.close()
    
    if not user:
        return "数据不存在", 404
        
    return render_template('edit.html', user=user)

# 4. 删除数据
@app.route('/delete/<int:id>', methods=['POST'])
def delete(id):
    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM users WHERE id = %s", (id,))
    mysql.connection.commit()
    cursor.close()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
