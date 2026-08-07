from flask import Flask, render_template, request, redirect, url_for, session, make_response
from flask_mysqldb import MySQL
import MySQLdb.cursors
import re
import csv
from io import StringIO
import logging
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
app.secret_key = 'your_secret_key_here'

# 配置文件上传路径与允许的图片格式
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

app.config['MYSQL_HOST'] = 'app-mysql'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'rootpassword123'
app.config['MYSQL_DB'] = 'TestDB'

mysql = MySQL(app)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.errorhandler(Exception)
def handle_exception(e):
    logging.error(f"系统捕获到未处理的异常: {e}")
    return render_template('error.html', error_msg="系统开小差了，请稍后再试！"), 500

@app.route('/login', methods=['GET', 'POST'])
def login():
    msg = ''
    if request.method == 'POST' and 'username' in request.form and 'password' in request.form:
        username = request.form['username']
        password = request.form['password']
        
        try:
            cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
            cursor.execute('SELECT * FROM accounts WHERE username = %s AND password = %s', (username, password))
            account = cursor.fetchone()
            
            if account:
                session['loggedin'] = True
                session['id'] = account['id']
                session['username'] = account['username']
                session['role'] = account.get('role', 'user')
                session['avatar'] = account.get('avatar', 'default_avatar.png')
                return redirect(url_for('index'))
            else:
                msg = '账号或密码错误！'
        except Exception as e:
            logging.error(f"登录数据库查询失败: {e}")
            msg = '数据库连接异常，请稍后重试！'
            
    return render_template('login.html', msg=msg)

@app.route('/register', methods=['GET', 'POST'])
def register():
    msg = ''
    if request.method == 'POST' and 'username' in request.form and 'password' in request.form:
        username = request.form['username']
        password = request.form['password']
        email = request.form.get('email', '').strip()
        
        try:
            cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
            cursor.execute('SELECT * FROM accounts WHERE username = %s', (username,))
            account = cursor.fetchone()
            
            if account:
                msg = '该账号已存在！'
            elif not re.match(r'[A-Za-z0-9]+', username):
                msg = '用户名只能包含数字和字母！'
            elif not username or not password:
                msg = '请填写完整信息！'
            else:
                cursor.execute('INSERT INTO accounts (username, password, role, email, avatar) VALUES (%s, %s, %s, %s, %s)', 
                               (username, password, 'user', email, 'default_avatar.png'))
                mysql.connection.commit()
                return redirect(url_for('login'))
        except Exception as e:
            logging.error(f"注册过程出错: {e}")
            msg = '系统异常，注册失败！'
            
    return render_template('register.html', msg=msg)

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    msg = ''
    success = ''
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        new_password = request.form['new_password'].strip()
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('SELECT * FROM accounts WHERE username = %s AND email = %s', (username, email))
        account = cursor.fetchone()
        
        if not account:
            msg = '用户名或绑定的邮箱不匹配！'
        elif not new_password:
            msg = '新密码不能为空！'
        else:
            cursor.execute('UPDATE accounts SET password = %s WHERE username = %s', (new_password, username))
            mysql.connection.commit()
            cursor.close()
            success = '密码重置成功，请前往登录！'
            
    return render_template('forgot_password.html', msg=msg, success=success)

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
        
    user_id = session['id']
    role = session.get('role', 'user')
    msg = ''
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    if request.method == 'POST':
        # 核心：处理头像上传与保存逻辑
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file and file.filename != '' and allowed_file(file.filename):
                filename = secure_filename(f"user_{user_id}_{file.filename}")
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                
                cursor.execute('UPDATE accounts SET avatar = %s WHERE id = %s', (filename, user_id))
                mysql.connection.commit()
                session['avatar'] = filename
                msg = '头像更新成功！'
        
        new_email = request.form.get('email', '').strip()
        if new_email:
            cursor.execute('UPDATE accounts SET email = %s WHERE id = %s', (new_email, user_id))
            mysql.connection.commit()
            msg = '个人资料更新成功！'

    cursor.execute('SELECT * FROM accounts WHERE id = %s', (user_id,))
    account = cursor.fetchone()
    
    cursor.execute('SELECT COUNT(*) FROM users WHERE user_id = %s AND status = "approved"', (user_id,))
    total_count = cursor.fetchone()['COUNT(*)']
    cursor.close()
    
    return render_template('profile.html', account=account, total_count=total_count, role=role, msg=msg)

@app.route('/change_password', methods=['GET', 'POST'])
def change_password():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
        
    msg = ''
    if request.method == 'POST' and 'old_password' in request.form and 'new_password' in request.form:
        old_password = request.form['old_password']
        new_password = request.form['new_password']
        user_id = session['id']
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('SELECT * FROM accounts WHERE id = %s AND password = %s', (user_id, old_password))
        account = cursor.fetchone()
        
        if not account:
            msg = '原密码输入错误！'
        elif not new_password.strip():
            msg = '新密码不能为空！'
        else:
            cursor.execute('UPDATE accounts SET password = %s WHERE id = %s', (new_password, user_id))
            mysql.connection.commit()
            cursor.close()
            session.clear()
            return redirect(url_for('login'))
        cursor.close()
        
    return render_template('change_password.html', msg=msg)

@app.route('/logout')
def logout():
    session.clear()
    response = make_response(redirect(url_for('login')))
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    return response

@app.route('/dashboard')
def dashboard():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
        
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT COUNT(*) as total FROM users")
    total_data = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as approved FROM users WHERE status = 'approved'")
    approved_count = cursor.fetchone()['approved']
    cursor.execute("SELECT COUNT(*) as pending FROM users WHERE status = 'pending'")
    pending_count = cursor.fetchone()['pending']
    cursor.execute("SELECT COUNT(*) as rejected FROM users WHERE status = 'rejected'")
    rejected_count = cursor.fetchone()['rejected']
    cursor.execute("SELECT COUNT(*) as users_count FROM accounts")
    users_count = cursor.fetchone()['users_count']
    cursor.close()
    
    return render_template('dashboard.html', 
                           username=session['username'], 
                           role=session.get('role'),
                           total_data=total_data,
                           approved_count=approved_count,
                           pending_count=pending_count,
                           rejected_count=rejected_count,
                           users_count=users_count)

@app.route('/', methods=['GET', 'POST'])
def index():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
        
    user_id = session['id']
    user_role = session.get('role', 'user')
    cursor = mysql.connection.cursor()
    
    if request.method == 'POST' and 'name' in request.form:
        name = request.form['name'].strip()
        if name:
            status = 'approved' if user_role == 'admin' else 'pending'
            cursor.execute("INSERT INTO users (name, user_id, status) VALUES (%s, %s, %s)", (name, user_id, status))
            mysql.connection.commit()
        return redirect(url_for('index'))

    search_query = request.args.get('q', '').strip()
    status_filter = request.args.get('status', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = 5
    if page < 1:
        page = 1
    offset = (page - 1) * per_page

    base_query = "SELECT id, name, status, user_id, reject_reason FROM users WHERE 1=1"
    count_query = "SELECT COUNT(*) FROM users WHERE 1=1"
    params = []

    if user_role != 'admin':
        base_query += " AND user_id = %s"
        count_query += " AND user_id = %s"
        params.append(user_id)

    if search_query:
        base_query += " AND name LIKE %s"
        count_query += " AND name LIKE %s"
        params.append(f"%{search_query}%")

    if status_filter:
        base_query += " AND status = %s"
        count_query += " AND status = %s"
        params.append(status_filter)
    else:
        if user_role != 'admin':
            base_query += " AND status IN ('approved', 'rejected')"
            count_query += " AND status IN ('approved', 'rejected')"

    base_query += " LIMIT %s OFFSET %s"
    
    cursor.execute(base_query, tuple(params) + (per_page, offset))
    data = cursor.fetchall()

    cursor.execute(count_query, tuple(params))
    total_count = cursor.fetchone()[0]
    cursor.close()
    
    total_pages = (total_count + per_page - 1) // per_page
    if total_pages < 1:
        total_pages = 1

    return render_template('index.html', data=data, page=page, total_pages=total_pages, username=session['username'], avatar=session.get('avatar', 'default_avatar.png'), search_query=search_query, status_filter=status_filter, offset=offset, role=user_role)

@app.route('/approve/<int:id>', methods=['POST'])
def approve_data(id):
    if 'loggedin' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE users SET status = 'approved', reject_reason = NULL WHERE id = %s", (id,))
    mysql.connection.commit()
    cursor.close()
    return redirect(url_for('index'))

@app.route('/reject/<int:id>', methods=['POST'])
def reject_data(id):
    if 'loggedin' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    reason = request.form.get('reject_reason', '未说明原因').strip()
    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE users SET status = 'rejected', reject_reason = %s WHERE id = %s", (reason, id))
    mysql.connection.commit()
    cursor.close()
    return redirect(url_for('index'))

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_data(id):
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    user_id = session['id']
    user_role = session.get('role', 'user')
    cursor = mysql.connection.cursor()
    
    if request.method == 'POST':
        new_name = request.form['name'].strip()
        if new_name:
            if user_role == 'admin':
                cursor.execute("UPDATE users SET name = %s WHERE id = %s", (new_name, id))
            else:
                cursor.execute("UPDATE users SET name = %s, status = 'pending', reject_reason = NULL WHERE id = %s AND user_id = %s", (new_name, id, user_id))
            mysql.connection.commit()
        cursor.close()
        return redirect(url_for('index'))
        
    if user_role == 'admin':
        cursor.execute("SELECT id, name FROM users WHERE id = %s", (id,))
    else:
        cursor.execute("SELECT id, name FROM users WHERE id = %s AND user_id = %s", (id, user_id))
    item = cursor.fetchone()
    cursor.close()
    if not item:
        return redirect(url_for('index'))
    return render_template('edit.html', item=item)

@app.route('/delete/<int:id>', methods=['POST'])
def delete_data(id):
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    user_id = session['id']
    user_role = session.get('role', 'user')
    cursor = mysql.connection.cursor()
    if user_role == 'admin':
        cursor.execute("DELETE FROM users WHERE id = %s", (id,))
    else:
        cursor.execute("DELETE FROM users WHERE id = %s AND user_id = %s", (id, user_id))
    mysql.connection.commit()
    cursor.close()
    return redirect(url_for('index'))

@app.route('/batch_delete', methods=['POST'])
def batch_delete():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    user_id = session['id']
    user_role = session.get('role', 'user')
    selected_ids = request.form.getlist('selected_ids')
    if selected_ids:
        cursor = mysql.connection.cursor()
        format_strings = ','.join(['%s'] * len(selected_ids))
        if user_role == 'admin':
            query = f"DELETE FROM users WHERE id IN ({format_strings})"
            cursor.execute(query, tuple(selected_ids))
        else:
            query = f"DELETE FROM users WHERE id IN ({format_strings}) AND user_id = %s"
            cursor.execute(query, tuple(selected_ids) + (user_id,))
        mysql.connection.commit()
        cursor.close()
    return redirect(url_for('index'))

@app.route('/export')
def export_data():
    if 'loggedin' not in session:
        return redirect(url_for('login'))
    user_id = session['id']
    role = session.get('role')
    cursor = mysql.connection.cursor()
    if role == 'admin':
        cursor.execute("SELECT id, name, status, reject_reason FROM users")
    else:
        cursor.execute("SELECT id, name, status, reject_reason FROM users WHERE user_id = %s AND status = 'approved'", (user_id,))
    data = cursor.fetchall()
    cursor.close()

    si = StringIO()
    writer = csv.writer(si)
    writer.writerow(['专属编号', '数据名称', '审核状态', '拒绝原因'])
    for index, row in enumerate(data, start=1):
        writer.writerow([index, row[1], row[2], row[3] or '无'])

    output = si.getvalue()
    response = make_response(output)
    response.headers["Content-Disposition"] = "attachment; filename=my_data.csv"
    response.headers["Content-type"] = "text/csv"
    return response

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
