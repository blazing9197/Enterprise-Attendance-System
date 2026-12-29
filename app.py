from config import Config
import MySQLdb.cursors
from flask import Flask, redirect, url_for, flash
import MySQLdb.cursors
from flask_mysqldb import MySQL
import MySQLdb.cursors
import random
import time
from flask import request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, g, current_app, request
import pymysql
from datetime import datetime, date
import calendar
from flask import Flask, render_template, session, jsonify, url_for
from datetime import datetime, date, time
import MySQLdb.cursors
from apscheduler.schedulers.background import BackgroundScheduler
import re
from datetime import date, datetime, timedelta
from flask import Flask, request, render_template, redirect, url_for, session, Response
import urllib.parse
import csv
from io import StringIO
from flask import make_response
import io

app = Flask(__name__, static_folder='static', template_folder='templates')
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY

# 初始化 MySQL
mysql = MySQL(app)

# === 登录接口（手机号 + 密码）===
@app.route('/api/login', methods=['POST'])
def login_post():
    data = request.get_json()
    phone = data.get('phone')
    password = data.get('password')
    role = data.get('role')

    # 写死考勤主管
    if role == "supervisor":
        if phone == "supervisor" and password == "123456":
            session['user_id'] = 0
            session['phone'] = "supervisor"
            session['role'] = "supervisor"
            session['full_name'] = "考勤主管"
            return jsonify({"success": True, "msg": "登录成功", "role": "supervisor"})

    # 数据库角色映射
    if role == "employee":
        role_db = "employee"
    elif role == "admin":  # 部门经理对应 admin
        role_db = "admin"
    else:
        return jsonify({"success": False, "msg": "角色错误"})

    cursor = mysql.connection.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE phone=%s AND password=%s AND role=%s",
        (phone, password, role_db)
    )
    user = cursor.fetchone()
    cursor.close()

    if user:
        session['user_id'] = user['user_id']
        session['phone'] = user['phone']
        session['role'] = user['role']
        session['full_name'] = user['username']
        return jsonify({"success": True, "msg": "登录成功", "role": user['role']})
    else:
        return jsonify({"success": False, "msg": "手机号、密码或角色错误"})

# === 员工 ===

@app.route('/employee/employee_main')
def employee_main():
    if 'user_id' not in session or session.get('role') != 'employee':
        return redirect(url_for('login_page'))
    return render_template('employee/employee_main.html', username=session['full_name'])


@app.route('/employee/home')
def employee_home():
    if 'user_id' not in session or session.get('role') != 'employee':
        return redirect(url_for('login_page'))
    return render_template('employee/employee_home.html',
                           username=session['full_name'],
                           bg_image=url_for('static', filename='static/img/employee_home.jpg'))

@app.route('/employee/info')
def employee_info():
    if 'user_id' not in session or session.get('role') != 'employee':
        return redirect(url_for('login_page'))

    user_id = session['user_id']

    cursor = mysql.connection.cursor()
    cursor.execute(
        "SELECT username, email, phone, department_id, role, gender, created_time FROM users WHERE user_id=%s",
        (user_id,)
    )
    user = cursor.fetchone()
    cursor.close()

    # 查询部门名称
    department_name = ''
    if user and user['department_id']:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "SELECT department_name FROM departments WHERE department_id=%s",
            (user['department_id'],)
        )
        dept = cursor.fetchone()
        cursor.close()
        if dept:
            department_name = dept['department_name']

    return render_template(
        'employee/employee_info.html',
        username=user['username'] if user else '',
        email=user['email'] if user else '',
        phone=user['phone'] if user else '',
        department=department_name,
        role=user['role'],
        gender=user['gender'] if user else '',
        created_time=user['created_time'].strftime("%Y-%m-%d %H:%M:%S") if user else '',
        update_url=url_for('employee_update_info')
    )
@app.route('/employee/info/update', methods=['POST'])
def employee_update_info():
    if 'user_id' not in session or session.get('role') != 'employee':
        return jsonify({'success': False, 'message': '请先登录'})

    user_id = session['user_id']
    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip()
    phone = request.form.get('phone', '').strip()
    gender = request.form.get('gender', '').strip()

    # 基本校验
    if not all([username, email, phone, gender]):
        return jsonify({'success': False, 'message': '所有字段不能为空'})

    # 电话号码格式校验
    if not re.match(r'^1[3-9]\d{9}$', phone):
        return jsonify({'success': False, 'message': '电话号码格式不正确，1开头，第二位3-9，总11位数字（如 13×××××××××）'})

    # 邮箱格式校验
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return jsonify({'success': False, 'message': '邮箱格式不正确，请输入有效的邮箱地址'})

    cursor = mysql.connection.cursor()
    try:
        # 检查用户是否存在
        cursor.execute("SELECT username FROM users WHERE user_id=%s", (user_id,))
        old = cursor.fetchone()
        if not old:
            cursor.close()
            return jsonify({'success': False, 'message': '用户不存在'})

        # ✅ 检查手机号唯一性
        cursor.execute("SELECT user_id FROM users WHERE phone=%s AND user_id!=%s", (phone, user_id))
        if cursor.fetchone():
            cursor.close()
            return jsonify({'success': False, 'message': '手机号已存在，请使用其他手机号'})

        # 更新用户信息
        cursor.execute("""
            UPDATE users
            SET username=%s, email=%s, phone=%s, gender=%s
            WHERE user_id=%s
        """, (username, email, phone, gender, user_id))

        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True, 'message': '修改成功'})

    except Exception as e:
        mysql.connection.rollback()
        cursor.close()
        return jsonify({'success': False, 'message': f'修改失败：{str(e)}'})

@app.route('/employee/attendance')
def employee_attendance():
    return render_template('employee/employee_attendance.html',
                           bg_image=url_for('static', filename=''))


# --- 判断今天是否节假日 ---
def check_holiday():
    today = date.today()
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT name FROM holidays WHERE holiday_date=%s", (today,))
    holiday = cursor.fetchone()
    cursor.close()
    if holiday:
        return f"今天是{holiday['name']}，放假啦！🎉"
    return None

# --- 判断是否在请假中（当天任意时间落在请假区间内都算请假） ---
def is_on_leave(user_id, current_time):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT * FROM leave_requests
        WHERE user_id=%s
          AND status='已批准'
          AND %s BETWEEN start_date AND end_date
    """, (user_id, current_time))
    leave = cursor.fetchone()
    cursor.close()
    return leave



# ===== 自动缺勤生成函数 =====
def generate_absent_record(user_id, username):
    today = date.today()
    now = datetime.now()
    weekday = today.weekday()  # 0=周一, 6=周日

    # ✅ 节假日、双休、请假：直接跳出，不生成缺勤
    if weekday >= 5 or check_holiday() or is_on_leave(user_id, now):
        return

    # ✅ 12点之前不判断缺勤
    noon = now.replace(hour=12, minute=0, second=0, microsecond=0)
    if now < noon:
        return

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT status FROM attendance WHERE user_id=%s AND attendance_date=%s", (user_id, today))
    record = cursor.fetchone()

    # ✅ 超过12点仍无签到 → 标记缺勤（防止重复插入）
    if not record:
        month = today.strftime('%Y-%m')
        cursor.execute("""
            INSERT INTO attendance (username, user_id, attendance_date, status, month)
            VALUES (%s, %s, %s, %s, %s)
        """, (username, user_id, today, '缺勤', month))
        mysql.connection.commit()
    cursor.close()


# ===== 员工签到 =====
@app.route('/api/employee/check-in', methods=['POST'])
def employee_check_in():
    if 'user_id' not in session:
        return jsonify({"message": "未登录"}), 401

    user_id = session['user_id']
    username = session.get('full_name', '未知')
    today = date.today()
    now = datetime.now()
    month = now.strftime('%Y-%m')
    weekday = today.weekday()

    # ✅ 优先判断：节假日 / 双休 / 请假
    holiday_msg = check_holiday()
    if holiday_msg:
        return jsonify({"message": holiday_msg})
    if weekday >= 5:
        return jsonify({"message": f"今天是周{['一','二','三','四','五','六','日'][weekday]}，放假啦！🎉"})

    # ✅ 先判断是否请假（任何时段请假都跳过打卡）
    leave_record = is_on_leave(user_id, now)
    if leave_record:
        return jsonify({"message": f"您当前在请假期间（{leave_record['leave_type']}），无需签到签退！"})

    # ✅ 之后才判断时间段
    five_am = now.replace(hour=5, minute=0, second=0, microsecond=0)
    twelve_pm = now.replace(hour=12, minute=0, second=0, microsecond=0)
    nine_am = now.replace(hour=9, minute=0, second=0, microsecond=0)

    if now < five_am:
        return jsonify({"message": "还未到签到时间，早上5点之后才能签到！"})
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM attendance WHERE user_id=%s AND attendance_date=%s", (user_id, today))
    record = cursor.fetchone()
    if record:
        if record['status'] == '缺勤':
            cursor.close()
            return jsonify({"message": "您今天已被记录为缺勤，无法签到！"})
        else:
            cursor.close()
            return jsonify({"message": "今天已签到过！"})

    # ✅ 签到成功：正常或迟到
    status = '正常' if now <= nine_am else '迟到'
    cursor.execute("""
        INSERT INTO attendance (username, user_id, attendance_date, check_in, status, month)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (username, user_id, today, now, status, month))
    mysql.connection.commit()
    cursor.close()
    return jsonify({"message": f"签到成功！时间：{now.strftime('%H:%M:%S')}，状态：{status}"})


# ===== 员工签退 =====
@app.route('/api/employee/check-out', methods=['POST'])
def employee_check_out():
    if 'user_id' not in session:
        return jsonify({"message": "未登录"}), 401

    user_id = session['user_id']
    now = datetime.now()
    today = date.today()
    weekday = today.weekday()

    # ✅ 优先判断：节假日 / 双休 / 请假
    holiday_msg = check_holiday()
    if holiday_msg:
        return jsonify({"message": holiday_msg})
    if weekday >= 5:
        return jsonify({"message": f"今天是周{['一','二','三','四','五','六','日'][weekday]}，放假啦！🎉"})
    leave_record = is_on_leave(user_id, now)
    if leave_record:
        return jsonify({"message": f"您当前在请假期间（{leave_record['leave_type']}），无需签到签退！"})

    # ✅ 签退时间控制
    five_pm = now.replace(hour=12, minute=0, second=0, microsecond=0)
    if now < five_pm:
        return jsonify({"message": "尚未到签退时间，12:00 之后才能签退！"})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM attendance WHERE user_id=%s AND attendance_date=%s", (user_id, today))
    record = cursor.fetchone()

    if not record:
        cursor.close()
        return jsonify({"message": "请先签到！"})
    if record['status'] == '缺勤':
        cursor.close()
        return jsonify({"message": "您今天已被记录为缺勤，无法签退！"})
    if record['check_out']:
        cursor.close()
        return jsonify({"message": "今天已签退过！"})

    # ✅ 状态判断：正常 / 早退 / 迟到
    status = record['status']
    if now < five_pm:
        status = '早退'
    elif status == '迟到':
        status = '迟到'
    else:
        status = '正常'

    cursor.execute("""
        UPDATE attendance
        SET check_out=%s, status=%s
        WHERE user_id=%s AND attendance_date=%s
    """, (now, status, user_id, today))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"message": f"签退成功！时间：{now.strftime('%H:%M:%S')}，状态：{status}"})

@app.route('/employee/attendance_list')
def employee_attendance_list():
    return render_template('employee/employee_attendance_list.html',
                           bg_image=url_for('static', filename='static/img/.jpg'))

@app.route('/api/employee/attendance-list')
def api_employee_attendance_list():
    if 'user_id' not in session or session.get('role') != 'employee':
        return jsonify([]), 401

    user_id = session['user_id']
    username = session.get('full_name', '未知')  # 获取员工姓名
    date_filter = request.args.get('date')  # YYYY-MM-DD

    today = date.today()
    now = datetime.now()

    # 如果查询的是今天，且当前时间超过17点，则自动生成缺勤
    if date_filter is None or date_filter == today.strftime("%Y-%m-%d"):
        if now.hour >= 17:
            generate_absent_record(user_id, username)

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    query = """
        SELECT user_id, username, attendance_date, check_in, check_out, status
        FROM attendance
        WHERE user_id=%s
    """
    params = [user_id]
    if date_filter:
        query += " AND attendance_date=%s"
        params.append(date_filter)

    cursor.execute(query, tuple(params))
    records = cursor.fetchall()
    cursor.close()

    # 格式化时间
    result = []
    for r in records:
        result.append({
            'user_id': r['user_id'],
            'username': r['username'],
            'attendance_date': r['attendance_date'].strftime("%Y-%m-%d"),
            'check_in': r['check_in'].strftime("%H:%M:%S") if r['check_in'] else None,
            'check_out': r['check_out'].strftime("%H:%M:%S") if r['check_out'] else None,
            'status': r['status']
        })

    return jsonify(result)

@app.route('/employee/leave_request')
def employee_leave_request():
    return render_template('employee/employee_leave_request.html',
                           bg_image=url_for('static', filename='static/img/employee_attendance_leave_request.jpg'))
@app.route('/employee/leave_request', methods=['POST'])
def submit_leave_request():
    if 'user_id' not in session:
        return jsonify({'success':False,'message':'请先登录'})
    user_id = session['user_id']
    leave_type = request.form.get('leave_type')
    start_datetime_str = request.form.get('start_datetime')
    end_datetime_str = request.form.get('end_datetime')
    reason = request.form.get('reason')
    if not all([leave_type,start_datetime_str,end_datetime_str,reason]):
        return jsonify({'success':False,'message':'请填写完整信息'})

    try:
        start_datetime = datetime.strptime(start_datetime_str,'%Y-%m-%dT%H:%M')
        end_datetime = datetime.strptime(end_datetime_str,'%Y-%m-%dT%H:%M')
        if start_datetime >= end_datetime:
            return jsonify({'success':False,'message':'开始时间不能大于或等于结束时间'})
        if start_datetime < datetime.now():
            return jsonify({'success':False,'message':'开始时间不能是过去的时间'})
    except ValueError:
        return jsonify({'success':False,'message':'日期时间格式错误'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 检查重叠
        cursor.execute("""
            SELECT status FROM leave_requests
            WHERE user_id=%s AND status IN ('待批准','已批准')
            AND ((start_date<=%s AND end_date>=%s) OR (start_date<=%s AND end_date>=%s))
        """,(user_id,end_datetime,end_datetime,start_datetime,start_datetime))
        existing = cursor.fetchone()
        if existing:
            msg = '您有待审批的请假申请，不能重复申请' if existing['status']=='待批准' else '您已有已批准的请假，不能重复申请'
            return jsonify({'success':False,'message':msg})

        # 获取部门经理
        cursor.execute("""
            SELECT d.user_id AS manager_id
            FROM users u
            LEFT JOIN departments d ON u.department_id=d.department_id
            WHERE u.user_id=%s
        """,(user_id,))
        result = cursor.fetchone()
        if not result or not result['manager_id']:
            return jsonify({'success':False,'message':'未找到部门经理，无法提交请假申请'})
        manager_id = result['manager_id']
        # 插入
        cursor.execute("""
            INSERT INTO leave_requests(user_id,leave_type,start_date,end_date,reason,approver_id,status)
            VALUES(%s,%s,%s,%s,%s,%s,'待批准')
        """,(user_id,leave_type,start_datetime,end_datetime,reason,manager_id))
        mysql.connection.commit()
        return jsonify({'success':True,'message':'请假申请提交成功，等待经理审批'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success':False,'message':f'提交失败:{str(e)}'})
    finally:
        cursor.close()

@app.route('/api/employee/leave_records')
def get_employee_leave_records():
    if 'user_id' not in session:
        return jsonify({'success':False,'message':'请先登录'})
    user_id = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute("""
            SELECT lr.leave_id, lr.leave_type, lr.start_date, lr.end_date, lr.reason,
                   lr.status, lr.reject_reason,
                   u.username AS approver_name
            FROM leave_requests lr
            LEFT JOIN users u ON lr.approver_id = u.user_id
            WHERE lr.user_id=%s
            ORDER BY lr.start_date DESC
        """,(user_id,))
        results = cursor.fetchall()
        leave_records=[]
        for row in results:
            leave_records.append({
                'leave_id':row['leave_id'],
                'leave_type':row['leave_type'],
                'start_date':row['start_date'].strftime('%Y-%m-%d'),
                'end_date':row['end_date'].strftime('%Y-%m-%d'),
                'start_datetime':row['start_date'].strftime('%Y-%m-%d %H:%M:%S'),
                'end_datetime':row['end_date'].strftime('%Y-%m-%d %H:%M:%S'),
                'reason':row['reason'],
                'status':row['status'],
                'reject_reason':row['reject_reason'] or '-',
                'approver_name':row['approver_name'] or '-'
            })
        return jsonify({'success':True,'leave_records':leave_records})
    except Exception as e:
        return jsonify({'success':False,'message':f'获取数据失败:{str(e)}'})
    finally:
        cursor.close()


@app.route('/employee/leave_request/edit', methods=['POST'])
def edit_leave_request():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '请先登录'})

    user_id = session['user_id']
    leave_id = request.form.get('leave_id')
    leave_type = request.form.get('leave_type')
    start_datetime_str = request.form.get('start_datetime')
    end_datetime_str = request.form.get('end_datetime')
    reason = request.form.get('reason')

    if not all([leave_id, leave_type, start_datetime_str, end_datetime_str, reason]):
        return jsonify({'success': False, 'message': '请填写完整信息'})

    try:
        start_datetime = datetime.strptime(start_datetime_str, '%Y-%m-%dT%H:%M')
        end_datetime = datetime.strptime(end_datetime_str, '%Y-%m-%dT%H:%M')
        if start_datetime >= end_datetime:
            return jsonify({'success': False, 'message': '开始时间不能大于或等于结束时间'})
        if start_datetime < datetime.now():
            return jsonify({'success': False, 'message': '开始时间不能是过去的时间'})
    except ValueError:
        return jsonify({'success': False, 'message': '日期时间格式错误'})

    cursor = mysql.connection.cursor()
    try:
        leave_id = int(request.form.get('leave_id'))
        # ✅ 修改此处：排除当前编辑的记录，避免误判重复申请
        cursor.execute("""
            SELECT status FROM leave_requests
            WHERE user_id=%s 
              AND leave_id<>%s 
              AND status IN ('待批准','已批准')
              AND ((start_date<=%s AND end_date>=%s) OR (start_date<=%s AND end_date>=%s))
        """, (user_id, leave_id, end_datetime, end_datetime, start_datetime, start_datetime))

        existing = cursor.fetchone()
        if existing:
            msg = '您有待审批的请假申请，不能重复申请' if existing['status'] == '待批准' else '您已有已批准的请假，不能重复申请'
            return jsonify({'success': False, 'message': msg})

        # ✅ 执行更新
        cursor.execute("""
            UPDATE leave_requests
            SET leave_type=%s, start_date=%s, end_date=%s, reason=%s
            WHERE leave_id=%s AND user_id=%s
        """, (leave_type, start_datetime, end_datetime, reason, leave_id, user_id))
        mysql.connection.commit()
        return jsonify({'success': True, 'message': '修改成功'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': str(e)})
    finally:
        cursor.close()

@app.route('/employee/leave_request/delete/<int:leave_id>', methods=['DELETE'])
def delete_leave_request(leave_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT status FROM leave_requests WHERE leave_id=%s", (leave_id,))
    record = cursor.fetchone()

    if not record:
        return jsonify({'success': False, 'message': '记录不存在'})
    if record['status'] != '待批准':
        return jsonify({'success': False, 'message': '该请假记录已审批，无法删除'})

    cursor.execute("DELETE FROM leave_requests WHERE leave_id=%s", (leave_id,))
    mysql.connection.commit()
    cursor.close()

    return jsonify({'success': True, 'message': '请假记录已删除'})

@app.route('/api/employee/delete_leave/<int:leave_id>', methods=['DELETE'])
def delete_leave_record(leave_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '请先登录'})

    user_id = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 确认这条记录属于当前用户
        cursor.execute("SELECT * FROM leave_requests WHERE leave_id=%s AND user_id=%s", (leave_id, user_id))
        record = cursor.fetchone()
        if not record:
            return jsonify({'success': False, 'message': '未找到记录或无权限删除'})

        # 删除记录
        cursor.execute("DELETE FROM leave_requests WHERE leave_id=%s", (leave_id,))
        mysql.connection.commit()
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'删除失败: {str(e)}'})
    finally:
        cursor.close()

@app.route('/employee/notice')
def employee_notice():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT n.notice_id, n.title, n.content, 
               u.username AS created_name, n.created_at,
               e.username AS updated_name, n.updated_at
        FROM notices n
        JOIN users u ON n.created_by = u.user_id
        LEFT JOIN users e ON n.updated_by = e.user_id
        ORDER BY n.updated_at DESC
    """)
    notices = cursor.fetchall()
    cursor.close()

    return render_template(
        'employee/employee_notice.html',
        notices=notices,
        bg_image=url_for('static', filename='')
    )



# === 部门经理 ===

@app.route('/admin/admin_main')
def admin_main():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login_page'))
    return render_template('admin/admin_main.html', username=session['full_name'])

@app.route('/admin/home')
def admin_home():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login_page'))
    return render_template('admin/admin_home.html',
                           username=session['full_name'],
                           bg_image=url_for('static', filename='static/img/employee_home.jpg'))

@app.route('/admin/info')
def admin_info():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login_page'))

    user_id = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # 查询部门经理自己信息
    cursor.execute("""
        SELECT u.username, u.email, u.phone, u.gender, u.role, u.created_time,
               d.department_name, u.department_id
        FROM users u
        LEFT JOIN departments d ON u.department_id = d.department_id
        WHERE u.user_id=%s
    """, (user_id,))
    manager = cursor.fetchone()

    # 查询本部门员工信息
    employees = []
    if manager and manager['department_id']:
        cursor.execute("""
            SELECT username, email, phone, gender, role, created_time
            FROM users
            WHERE department_id=%s AND user_id != %s
        """, (manager['department_id'], user_id))
        employees = cursor.fetchall()

    cursor.close()
    return render_template(
        'admin/admin_info.html',
        manager=manager,
        employees=employees,
        update_url=url_for('admin_update_info')
    )

@app.route('/admin/update_info', methods=['POST'])
def admin_update_info():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': '无权限修改'})

    user_id = session['user_id']
    username = request.form.get('username', '').strip()
    gender = request.form.get('gender', '').strip()
    email = request.form.get('email', '').strip()
    phone = request.form.get('phone', '').strip()

    # 基本校验
    if not all([username, email, phone, gender]):
        return jsonify({'success': False, 'message': '所有字段不能为空'})

    # 电话号码格式校验
    if not re.match(r'^1[3-9]\d{9}$', phone):
        return jsonify({'success': False, 'message': '电话号码格式不正确，1开头，第二位3-9，总11位数字（如 13×××××××××）'})

    # 邮箱格式校验
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return jsonify({'success': False, 'message': '邮箱格式不正确，请输入有效的邮箱地址'})

    cursor = mysql.connection.cursor()
    try:
        # ✅ 检查手机号唯一性
        cursor.execute("SELECT user_id FROM users WHERE phone=%s AND user_id!=%s", (phone, user_id))
        if cursor.fetchone():
            cursor.close()
            return jsonify({'success': False, 'message': '手机号已存在，请使用其他手机号'})

        # 更新信息
        cursor.execute("""
            UPDATE users
            SET username=%s, gender=%s, email=%s, phone=%s
            WHERE user_id=%s
        """, (username, gender, email, phone, user_id))
        mysql.connection.commit()
        cursor.close()
        return jsonify({'success': True, 'message': '修改成功'})
    except Exception as e:
        mysql.connection.rollback()
        cursor.close()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/admin/attendance')
def admin_attendance():
    return render_template('admin/admin_attendance.html',
                           bg_image=url_for('static', filename='static/img/.jpg'))


# --- 判断今天是否节假日 ---
def check_holiday():
    today = date.today()
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT name FROM holidays WHERE holiday_date=%s", (today,))
    holiday = cursor.fetchone()
    cursor.close()
    if holiday:
        return f"今天是{holiday['name']}，放假啦！🎉"
    return None

# --- 判断是否在请假中（当天任意时间落在请假区间内都算请假） ---
# --- 判断员工今天是否有请假（当天任意时间有请假都算） ---
def is_on_leave_today(user_id):
    today_start = datetime.combine(date.today(), datetime.min.time())
    today_end = datetime.combine(date.today(), datetime.max.time())
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT * FROM leave_requests
        WHERE user_id=%s
          AND status='已批准'
          AND (
                (start_date <= %s AND end_date >= %s) OR
                (start_date <= %s AND end_date >= %s) OR
                (start_date >= %s AND end_date <= %s)
              )
    """, (user_id, today_start, today_start,
          today_end, today_end,
          today_start, today_end))
    leave = cursor.fetchone()
    cursor.close()
    return leave

@app.route('/api/admin/check-in', methods=['POST'])
def admin_check_in():
    if 'user_id' not in session:
        return jsonify({"message": "未登录"}), 401

    user_id = session['user_id']
    username = session.get('full_name', '未知')
    today = date.today()
    now = datetime.now()
    month = now.strftime('%Y-%m')
    weekday = today.weekday()

    # ✅ 优先判断：节假日 / 双休 / 请假
    holiday_msg = check_holiday()
    if holiday_msg:
        return jsonify({"message": holiday_msg})
    if weekday >= 5:
        return jsonify({"message": f"今天是周{['一', '二', '三', '四', '五', '六', '日'][weekday]}，放假啦！🎉"})

    leave_record = is_on_leave(user_id, now)
    if leave_record:
        return jsonify({"message": f"您今天请假（{leave_record['leave_type']}），无需签到签退！"})

    # ✅ 之后才判断时间段
    five_am = now.replace(hour=5, minute=0, second=0, microsecond=0)
    twelve_pm = now.replace(hour=12, minute=0, second=0, microsecond=0)
    nine_am = now.replace(hour=9, minute=0, second=0, microsecond=0)

    if now < five_am:
        return jsonify({"message": "还未到签到时间，早上5点之后才能签到！"})
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT status FROM attendance WHERE user_id=%s AND attendance_date=%s", (user_id, today))
    record = cursor.fetchone()
    if record:
        if record['status'] == '缺勤':
            cursor.close()
            return jsonify({"message": "您今天已被记录为缺勤，无法签到！"})
        cursor.close()
        return jsonify({"message": "今天已签到过！"})

    # ✅ 签到成功：正常或迟到
    status = '正常' if now <= nine_am else '迟到'
    cursor.execute("""
        INSERT INTO attendance (username, user_id, attendance_date, check_in, status, month)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (username, user_id, today, now, status, month))
    mysql.connection.commit()
    cursor.close()
    return jsonify({"message": f"签到成功！时间：{now.strftime('%H:%M:%S')}，状态：{status}"})

# ===== 部门经理签退 =====
@app.route('/api/admin/check-out', methods=['POST'])
def admin_check_out():
    if 'user_id' not in session:
        return jsonify({"message": "未登录"}), 401

    user_id = session['user_id']
    now = datetime.now()
    today = date.today()
    weekday = today.weekday()

    # ✅ 优先判断：节假日 / 双休 / 请假
    holiday_msg = check_holiday()
    if holiday_msg:
        return jsonify({"message": holiday_msg})
    if weekday >= 5:
        return jsonify({"message": f"今天是周{['一','二','三','四','五','六','日'][weekday]}，放假啦！🎉"})
    leave_record = is_on_leave(user_id, now)
    leave_record = is_on_leave(user_id, now)
    if leave_record:
        return jsonify({"message": f"您今天请假（{leave_record['leave_type']}），无需签到签退！"})

    # ✅ 签退时间控制
    five_pm = now.replace(hour=12, minute=0, second=0, microsecond=0)
    if now < five_pm:
        return jsonify({"message": "尚未到签退时间，12:00 之后才能签退！"})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM attendance WHERE user_id=%s AND attendance_date=%s", (user_id, today))
    record = cursor.fetchone()

    if not record:
        cursor.close()
        return jsonify({"message": "请先签到！"})
    if record['status'] == '缺勤':
        cursor.close()
        return jsonify({"message": "您今天已被记录为缺勤，无法签退！"})
    if record['check_out']:
        cursor.close()
        return jsonify({"message": "今天已签退过！"})

    # ✅ 状态判断：正常 / 早退 / 迟到
    status = record['status']
    if now < five_pm:
        status = '早退'
    elif status == '迟到':
        status = '迟到'
    else:
        status = '正常'

    cursor.execute("""
        UPDATE attendance
        SET check_out=%s, status=%s
        WHERE user_id=%s AND attendance_date=%s
    """, (now, status, user_id, today))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"message": f"签退成功！时间：{now.strftime('%H:%M:%S')}，状态：{status}"})

@app.route('/admin/attendance/list')
def admin_attendance_list():
    return render_template('admin/admin_attendance_list.html',
                           bg_image=url_for('static', filename=''))

@app.route('/api/admin/attendance-list')
def api_admin_attendance_list():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify([]), 401

    user_id = session['user_id']
    date_filter = request.args.get('date') or datetime.now().strftime('%Y-%m-%d')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # 取管理员所在部门
    cursor.execute("SELECT department_id FROM users WHERE user_id=%s", (user_id,))
    dept = cursor.fetchone()
    if not dept:
        cursor.close()
        return jsonify([])

    dept_id = dept['department_id']

    # 获取本部门所有员工
    cursor.execute("SELECT user_id, username FROM users WHERE department_id=%s", (dept_id,))
    users = cursor.fetchall()

    # 查询当天已签到员工
    cursor.execute("""
        SELECT user_id, check_in, check_out, status
        FROM attendance
        WHERE attendance_date=%s
    """, (date_filter,))
    attendance_records = cursor.fetchall()
    cursor.close()

    attendance_dict = {r['user_id']: r for r in attendance_records}

    now = datetime.now()
    noon_time = datetime.strptime(date_filter + " 12:00:00", "%Y-%m-%d %H:%M:%S")

    result = []
    for u in users:
        record = attendance_dict.get(u['user_id'])
        if record:
            check_in = record['check_in'].strftime("%H:%M:%S") if record['check_in'] else None
            check_out = record['check_out'].strftime("%H:%M:%S") if record['check_out'] else None
            status = record['status']
        else:
            # 没签到的情况判断
            if now < noon_time:
                status = "-"
            else:
                status = "缺勤"
            check_in = None
            check_out = None

        result.append({
            'user_id': u['user_id'],
            'username': u['username'],
            'check_in': check_in,
            'check_out': check_out,
            'status': status
        })

    return jsonify(result)

@app.route('/admin/leave_approval')
def admin_leave_approval():
    return render_template('admin/admin_leave_approval.html',
                           bg_image=url_for('static', filename='static/img/admin_leave_approval.jpg'))

# ===== 获取当前经理所在部门的待审批请假 =====
@app.route('/admin/leave_approval/department')
def get_department_leave_requests():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': '无权限访问'})

    manager_id = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 查出经理的部门ID
        cursor.execute("SELECT department_id FROM users WHERE user_id=%s", (manager_id,))
        dept = cursor.fetchone()
        if not dept:
            return jsonify({'success': False, 'message': '未找到经理所属部门'})

        dept_id = dept['department_id']

        # 查询该部门的待审批请假，排除经理自己的
        query = """
            SELECT lr.leave_id, lr.leave_type, lr.start_date, lr.end_date, lr.reason, lr.status,
                   u.username, u.user_id, d.department_name
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            JOIN departments d ON u.department_id = d.department_id
            WHERE d.department_id = %s
              AND lr.status = '待批准'
              AND lr.user_id != %s
            ORDER BY lr.start_date DESC
        """
        cursor.execute(query, (dept_id, manager_id))
        results = cursor.fetchall()

        requests = [{
            'leave_id': r['leave_id'],
            'leave_type': r['leave_type'],
            'start_date': r['start_date'].strftime("%Y-%m-%d %H:%M:%S") if r['start_date'] else '',
            'end_date': r['end_date'].strftime("%Y-%m-%d %H:%M:%S") if r['end_date'] else '',
            'reason': r['reason'],
            'status': r['status'],
            'username': r['username'],
            'user_id': r['user_id'],
            'department_name': r['department_name']
        } for r in results]

        return jsonify({'success': True, 'requests': requests})

    except Exception as e:
        return jsonify({'success': False, 'message': f'获取数据失败: {str(e)}'})

    finally:
        cursor.close()

# ===== 经理批准请假 =====
@app.route('/admin/leave_approval/<int:leave_id>/approve', methods=['POST'])
def approve_leave_approval(leave_id):
    """经理批准请假"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': '无权限操作'})

    manager_id = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 验证该请假申请是否属于当前经理的部门
        cursor.execute("""
            SELECT lr.leave_id 
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            JOIN departments d ON u.department_id = d.department_id
            WHERE lr.leave_id = %s AND d.user_id = %s AND lr.status = '待批准'
        """, (leave_id, manager_id))

        result = cursor.fetchone()
        if not result:
            return jsonify({'success': False, 'message': '未找到请假申请或无权操作'})

        # 更新状态
        cursor.execute("UPDATE leave_requests SET status = '已批准' WHERE leave_id = %s", (leave_id,))
        mysql.connection.commit()

        return jsonify({'success': True, 'message': '请假已批准'})

    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'操作失败: {str(e)}'})
    finally:
        cursor.close()

# ===== 经理拒绝请假 =====
@app.route('/admin/leave_approval/<int:leave_id>/reject', methods=['POST'])
def reject_leave_request(leave_id):
    """经理拒绝请假"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': '无权限操作'})

    manager_id = session['user_id']
    reject_reason = request.form.get('reject_reason')
    if not reject_reason:
        return jsonify({'success': False, 'message': '拒绝理由不能为空'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 验证该请假申请是否属于当前经理的部门
        cursor.execute("""
            SELECT lr.leave_id 
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            JOIN departments d ON u.department_id = d.department_id
            WHERE lr.leave_id = %s AND d.user_id = %s AND lr.status = '待批准'
        """, (leave_id, manager_id))

        result = cursor.fetchone()
        if not result:
            return jsonify({'success': False, 'message': '未找到请假申请或无权操作'})

        # 更新状态
        cursor.execute("UPDATE leave_requests SET status = '拒绝', reject_reason = %s WHERE leave_id = %s",
                       (reject_reason, leave_id))
        mysql.connection.commit()

        return jsonify({'success': True, 'message': '请假已拒绝'})

    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'操作失败: {str(e)}'})
    finally:
        cursor.close()

# 批量批准
@app.route('/admin/leave_approval/batch_approve', methods=['POST'])
def batch_approve_leave_requests():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': '无权限操作'})

    manager_id = session['user_id']
    data = request.get_json()
    leave_ids = data.get('leave_ids', [])

    if not leave_ids:
        return jsonify({'success': False, 'message': '未选择请假申请'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 查经理所属部门
        cursor.execute("SELECT department_id FROM users WHERE user_id=%s", (manager_id,))
        dept = cursor.fetchone()
        if not dept:
            return jsonify({'success': False, 'message': '未找到经理所属部门'})
        dept_id = dept['department_id']

        success_count, fail_count = 0, 0
        for leave_id in leave_ids:
            cursor.execute("""
                SELECT lr.leave_id 
                FROM leave_requests lr
                JOIN users u ON lr.user_id = u.user_id
                WHERE lr.leave_id=%s AND u.department_id=%s AND lr.status='待批准'
            """, (leave_id, dept_id))
            if cursor.fetchone():
                cursor.execute("UPDATE leave_requests SET status='已批准', approver_id=%s WHERE leave_id=%s",
                               (manager_id, leave_id))
                success_count += 1
            else:
                fail_count += 1

        mysql.connection.commit()
        return jsonify({'success': True, 'message': f'批准完成：成功 {success_count} 个，失败 {fail_count} 个'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'批量批准失败: {str(e)}'})
    finally:
        cursor.close()

# ===== 经理查看部门员工请假记录 =====
@app.route('/admin/leave_approval/all')
def get_all_leave_requests():
    """获取当前经理所在部门员工的所有请假记录"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': '无权限访问'})

    manager_id = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 查询经理所在部门的所有员工请假记录，排除经理自己
        query = """
            SELECT lr.leave_id, lr.leave_type, lr.start_date, lr.end_date, lr.reason, lr.status,
                   lr.reject_reason, lr.approver_id, u.username AS employee_name, d.department_name,
                   a.username AS approver_name
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            JOIN departments d ON u.department_id = d.department_id
            LEFT JOIN users a ON lr.approver_id = a.user_id
            WHERE d.user_id = %s AND lr.user_id != %s
            ORDER BY lr.start_date DESC
        """
        cursor.execute(query, (manager_id, manager_id))
        results = cursor.fetchall()

        records = []
        for row in results:
            records.append({
                'leave_id': row['leave_id'],
                'employee_name': row['employee_name'],
                'leave_type': row['leave_type'],
                'start_date': row['start_date'].strftime("%Y-%m-%d %H:%M:%S") if row['start_date'] else '',
                'end_date': row['end_date'].strftime("%Y-%m-%d %H:%M:%S") if row['end_date'] else '',
                'reason': row['reason'],
                'status': row['status'],
                'approver_name': row['approver_name'] or '',
                'reject_reason': row['reject_reason'] or ''
            })

        return jsonify({'success': True, 'requests': records})

    except Exception as e:
        return jsonify({'success': False, 'message': f'获取数据失败: {str(e)}'})
    finally:
        cursor.close()


# ===== 查询部门员工请假记录（支持查询参数） =====
@app.route('/admin/leave_approval/query')
def query_leave_requests():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': '无权限访问'})

    manager_id = session['user_id']
    mode = request.args.get('mode', '')
    field = request.args.get('field', '')
    value = request.args.get('value', '').strip()
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 查经理所在部门
        cursor.execute("SELECT department_id FROM users WHERE user_id=%s", (manager_id,))
        dept = cursor.fetchone()
        if not dept:
            return jsonify({'success': False, 'message': '未找到经理所属部门'})
        dept_id = dept['department_id']

        # 基础 SQL
        query = """
            SELECT lr.leave_id, lr.leave_type, lr.start_date, lr.end_date, lr.reason, lr.status,
                   lr.reject_reason, lr.approver_id, u.username AS employee_name,
                   a.username AS approver_name
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            LEFT JOIN users a ON lr.approver_id = a.user_id
            WHERE u.department_id=%s AND lr.user_id != %s
        """
        params = [dept_id, manager_id]

        # 添加查询条件
        if mode in ['exact', 'fuzzy'] and value and field in ['name', 'leave_type', 'status']:
            if field == 'name':
                field_name = 'u.username'
            elif field == 'leave_type':
                field_name = 'lr.leave_type'
            elif field == 'status':
                field_name = 'lr.status'
            if mode == 'exact':
                query += f" AND {field_name}=%s"
                params.append(value)
            else:  # fuzzy
                query += f" AND {field_name} LIKE %s"
                params.append(f"%{value}%")
        elif mode == 'range' and field=='leave_date' and start_date and end_date:
            query += " AND lr.start_date >= %s AND lr.end_date <= %s"
            params.extend([start_date, end_date])

        query += " ORDER BY lr.start_date DESC"
        cursor.execute(query, params)
        results = cursor.fetchall()

        records = []
        for row in results:
            records.append({
                'leave_id': row['leave_id'],
                'employee_name': row['employee_name'],
                'leave_type': row['leave_type'],
                'start_date': row['start_date'].strftime("%Y-%m-%d %H:%M:%S") if row['start_date'] else '',
                'end_date': row['end_date'].strftime("%Y-%m-%d %H:%M:%S") if row['end_date'] else '',
                'reason': row['reason'],
                'status': row['status'],
                'approver_name': row['approver_name'] or '',
                'reject_reason': row['reject_reason'] or ''
            })

        return jsonify({'success': True, 'requests': records})

    except Exception as e:
        return jsonify({'success': False, 'message': f'查询失败: {str(e)}'})
    finally:
        cursor.close()


# ===== 导出 CSV（部门经理版，只导出自己部门的员工） =====
@app.route('/admin/leave_approval/export')
def admin_leave_export():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': '无权限访问'})

    admin_id = session['user_id']
    mode = request.args.get('mode', '')
    field = request.args.get('field', '')
    value = request.args.get('value', '').strip()
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 查管理员所属部门
        cursor.execute("SELECT department_id FROM users WHERE user_id=%s", (admin_id,))
        dept = cursor.fetchone()
        if not dept:
            return jsonify({'success': False, 'message': '未找到管理员所属部门'})
        dept_id = dept['department_id']

        # 主查询：限定同部门的员工（role='employee'）
        query = """
            SELECT u.username AS employee_name, lr.leave_type, lr.start_date, lr.end_date,
                   lr.reason, lr.status, a.username AS approver_name, lr.reject_reason
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            LEFT JOIN users a ON lr.approver_id = a.user_id
            WHERE u.department_id = %s AND u.role = 'employee'
        """
        params = [dept_id]

        # === 查询条件处理 ===
        if mode in ['exact', 'fuzzy'] and value and field in ['name', 'leave_type', 'status']:
            if field == 'name':
                field_name = 'u.username'
            elif field == 'leave_type':
                field_name = 'lr.leave_type'
            elif field == 'status':
                field_name = 'lr.status'
            if mode == 'exact':
                query += f" AND {field_name}=%s"
                params.append(value)
            else:
                query += f" AND {field_name} LIKE %s"
                params.append(f"%{value}%")
        elif mode == 'range' and field == 'leave_date' and start_date and end_date:
            query += " AND lr.start_date >= %s AND lr.end_date <= %s"
            params.extend([start_date, end_date])

        query += " ORDER BY lr.start_date DESC"
        cursor.execute(query, params)
        results = cursor.fetchall()

        # === 生成 CSV ===
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['员工姓名','请假类型','开始时间','结束时间','理由','状态','审批人','拒绝原因'])
        for r in results:
            writer.writerow([
                r['employee_name'],
                r['leave_type'],
                r['start_date'].strftime("%Y-%m-%d %H:%M:%S") if r['start_date'] else '',
                r['end_date'].strftime("%Y-%m-%d %H:%M:%S") if r['end_date'] else '',
                r['reason'] or '',
                r['status'] or '',
                r['approver_name'] or '',
                r['reject_reason'] or ''
            ])

        output.seek(0)
        return Response(
            output,
            mimetype='text/csv',
            headers={
                "Content-Disposition": f"attachment;filename=admin_leave_records_{datetime.now().strftime('%Y%m%d')}.csv"
            }
        )

    except Exception as e:
        return jsonify({'success': False, 'message': f'导出失败: {str(e)}'})
    finally:
        cursor.close()

@app.route('/admin/leave_request')
def admin_leave_request():
    return render_template(
        'admin/admin_leave_request.html',
        bg_image=url_for('static', filename='static/img/employee_leave_request.jpg')
    )

@app.route('/admin/leave_request', methods=['POST'])
def submit_admin_leave_request():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '请先登录'})

    user_id = session['user_id']
    leave_type = request.form.get('leave_type')
    start_datetime_str = request.form.get('start_datetime')
    end_datetime_str = request.form.get('end_datetime')
    reason = request.form.get('reason')

    if not all([leave_type, start_datetime_str, end_datetime_str, reason]):
        return jsonify({'success': False, 'message': '请填写完整信息'})

    try:
        start_datetime = datetime.strptime(start_datetime_str, '%Y-%m-%dT%H:%M')
        end_datetime = datetime.strptime(end_datetime_str, '%Y-%m-%dT%H:%M')

        if start_datetime >= end_datetime:
            return jsonify({'success': False, 'message': '开始时间不能大于或等于结束时间'})
        if start_datetime < datetime.now():
            return jsonify({'success': False, 'message': '开始时间不能是过去的时间'})
    except ValueError:
        return jsonify({'success': False, 'message': '日期时间格式错误'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 检查重叠请假
        cursor.execute("""
            SELECT status FROM leave_requests
            WHERE user_id=%s AND status IN ('待批准','已批准')
            AND ((start_date<=%s AND end_date>=%s) OR (start_date<=%s AND end_date>=%s))
        """, (user_id, end_datetime, end_datetime, start_datetime, start_datetime))
        existing = cursor.fetchone()
        if existing:
            msg = '您有待审批的请假申请，不能重复申请' if existing['status'] == '待批准' else '您已有已批准的请假，不能重复申请'
            return jsonify({'success': False, 'message': msg})

        # 部门经理请假无需上级审批，审批人可设置为空
        cursor.execute("""
            INSERT INTO leave_requests(user_id, leave_type, start_date, end_date, reason, approver_id, status)
            VALUES(%s, %s, %s, %s, %s, %s, '待批准')
        """, (user_id, leave_type, start_datetime, end_datetime, reason, None))

        mysql.connection.commit()
        return jsonify({'success': True, 'message': '请假申请提交成功，等待审批'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'提交失败: {str(e)}'})
    finally:
        cursor.close()

@app.route('/api/admin/leave_records')
def get_admin_leave_records():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '请先登录'})

    user_id = session['user_id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute("""
            SELECT lr.leave_id, lr.leave_type, lr.start_date, lr.end_date, lr.reason,
                   lr.status, lr.reject_reason,
                   u.username AS approver_name
            FROM leave_requests lr
            LEFT JOIN users u ON lr.approver_id = u.user_id
            WHERE lr.user_id=%s
            ORDER BY lr.start_date DESC
        """, (user_id,))
        results = cursor.fetchall()

        leave_records = []
        for row in results:
            leave_records.append({
                'leave_id': row['leave_id'],
                'leave_type': row['leave_type'],
                'start_date': row['start_date'].strftime('%Y-%m-%d'),
                'end_date': row['end_date'].strftime('%Y-%m-%d'),
                'start_datetime': row['start_date'].strftime('%Y-%m-%d %H:%M:%S'),
                'end_datetime': row['end_date'].strftime('%Y-%m-%d %H:%M:%S'),
                'reason': row['reason'],
                'status': row['status'],
                'reject_reason': row['reject_reason'] or '-',
                'approver_name': row['approver_name'] or '-'
            })
        return jsonify({'success': True, 'leave_records': leave_records})
    except Exception as e:
        return jsonify({'success': False, 'message': f'获取数据失败: {str(e)}'})
    finally:
        cursor.close()

# ✅ 编辑请假记录
@app.route('/api/admin/edit_leave/<int:leave_id>', methods=['POST'])
def edit_leave(leave_id):
    data = request.get_json()
    leave_type = data.get('leave_type')
    start_date = data.get('start_date')
    start_time = data.get('start_time')
    end_date = data.get('end_date')
    end_time = data.get('end_time')
    reason = data.get('reason')

    # ✅ 合并日期与时间
    start_datetime_str = f"{start_date} {start_time}:00"
    end_datetime_str = f"{end_date} {end_time}:00"

    try:
        start_datetime = datetime.strptime(start_datetime_str, '%Y-%m-%d %H:%M:%S')
        end_datetime = datetime.strptime(end_datetime_str, '%Y-%m-%d %H:%M:%S')

        # ✅ 时间逻辑校验
        if start_datetime >= end_datetime:
            return jsonify({'success': False, 'message': '开始时间不能大于或等于结束时间'})
        if start_datetime < datetime.now():
            return jsonify({'success': False, 'message': '开始时间不能是过去的时间'})
    except ValueError:
        return jsonify({'success': False, 'message': '日期时间格式错误'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 检查记录是否存在且可编辑
        cursor.execute("SELECT user_id, status FROM leave_requests WHERE leave_id = %s", (leave_id,))
        record = cursor.fetchone()

        if not record:
            return jsonify({'success': False, 'message': '记录不存在'})
        if record['status'] != '待批准':
            return jsonify({'success': False, 'message': '该请假记录已审批，无法编辑'})

        user_id = record['user_id']

        # ✅ 检查是否有重叠的待审批或已批准请假
        cursor.execute("""
            SELECT status FROM leave_requests
            WHERE user_id=%s AND leave_id!=%s AND status IN ('待批准','已批准')
            AND ((start_date<=%s AND end_date>=%s) OR (start_date<=%s AND end_date>=%s))
        """, (user_id, leave_id, end_datetime, end_datetime, start_datetime, start_datetime))
        existing = cursor.fetchone()
        if existing:
            msg = '您有待审批的请假申请，不能重复申请' if existing['status'] == '待批准' else '您已有已批准的请假，不能重复申请'
            return jsonify({'success': False, 'message': msg})

        # ✅ 更新记录
        sql = """
            UPDATE leave_requests
            SET leave_type = %s, start_date = %s, end_date = %s, reason = %s
            WHERE leave_id = %s
        """
        cursor.execute(sql, (leave_type, start_datetime, end_datetime, reason, leave_id))
        mysql.connection.commit()

        return jsonify({'success': True, 'message': '修改成功'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'修改失败: {str(e)}'})
    finally:
        cursor.close()

# ✅ 删除请假记录
@app.route('/api/admin/delete_leave/<int:leave_id>', methods=['DELETE'])
def delete_leave(leave_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 检查请假记录是否存在
        cursor.execute("SELECT status FROM leave_requests WHERE leave_id = %s", (leave_id,))
        record = cursor.fetchone()
        if not record:
            return jsonify({'success': False, 'message': '记录不存在'})

        # 已审批的记录不允许删除
        if record['status'] != '待批准':
            return jsonify({'success': False, 'message': '该请假记录已审批，无法删除'})

        # 删除操作
        cursor.execute("DELETE FROM leave_requests WHERE leave_id = %s", (leave_id,))
        mysql.connection.commit()

        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'删除失败: {str(e)}'})
    finally:
        cursor.close()

def get_db():
    """返回一个 pymysql 连接（保存在 flask.g 中复用）"""
    if 'db' not in g:
        g.db = pymysql.connect(
            host=current_app.config.get("MYSQL_HOST", "127.0.0.1"),
            user=current_app.config.get("MYSQL_USER", "root"),
            password=current_app.config.get("MYSQL_PASSWORD", ""),
            db=current_app.config.get("MYSQL_DB", ""),
            charset=current_app.config.get("MYSQL_CHARSET", "utf8mb4"),
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True
        )
    return g.db

@app.teardown_appcontext
def close_db(exc):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def month_date_range(month_str):
    """输入 'YYYY-MM' 返回 (first_date, last_date)"""
    year, mon = map(int, month_str.split('-'))
    first = date(year, mon, 1)
    last_day = calendar.monthrange(year, mon)[1]
    last = date(year, mon, last_day)
    return first, last

def count_weekdays(start_date, end_date):
    """返回两个日期间（包含端点）的工作日数量（周一~周五）"""
    days = (end_date - start_date).days + 1
    full_weeks, extra = divmod(days, 7)
    # 每周5个工作日
    weekdays = full_weeks * 5
    for i in range(extra):
        cur = start_date + timedelta(days=full_weeks * 7 + i)
        if cur.weekday() < 5:  # 0-4 are Mon-Fri
            weekdays += 1
    return weekdays

def get_holiday_days(cursor, start_date, end_date):
    """
    如果你有 holidays 表，返回在区间内的节假日天数（会从工作日里扣除）。
    holidays 表假定字段：holiday_date DATE
    如果没有该表则返回 0。
    """
    try:
        cursor.execute("""
            SELECT COUNT(*) AS cnt FROM holidays
            WHERE holiday_date BETWEEN %s AND %s
        """, (start_date, end_date))
        r = cursor.fetchone()
        return int(r['cnt']) if r else 0
    except Exception:
        # 如果没有 holidays 表或其他错误，退回为 0
        return 0

def get_approved_leave_days(cursor, user_id, start_date, end_date):
    """
    统计用户在给定区间内被批准的请假天数（按日期拆分去重）。
    假定 leave_requests 字段：user_id, start_date, end_date, status
    status='已批准' 表示不计缺勤。
    """
    try:
        cursor.execute("""
            SELECT start_date, end_date FROM leave_requests
            WHERE user_id=%s AND status IN ('已批准','已同意','approved')
            AND NOT (end_date < %s OR start_date > %s)
        """, (user_id, start_date, end_date))
        rows = cursor.fetchall()
        leave_days = set()
        for r in rows:
            s = max(r['start_date'], start_date)
            e = min(r['end_date'], end_date)
            d = (e - s).days + 1
            for i in range(d):
                leave_days.add((s + timedelta(days=i)).isoformat())
        return len(leave_days)
    except Exception:
        return 0

@app.route('/admin/salary', methods=['GET'])
def admin_salary():
    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    first_date, last_date = month_date_range(month)
    today = date.today()

    db = get_db()
    g.db = db
    cursor = db.cursor()

    # 获取部门员工及基本工资
    manager_id = session.get('user_id')  # 当前登录的经理ID

    cursor.execute("""
        SELECT u.user_id, u.username, u.role, d.department_name
        FROM users u
        LEFT JOIN departments d ON u.department_id = d.department_id
        WHERE u.role='employee' AND d.user_id=%s
    """, (manager_id,))
    users = cursor.fetchall()

    salary_list = []

    for u in users:
        user_id = u['user_id']

        # 查询本月签到记录
        cursor.execute("""
            SELECT COUNT(*) AS total_days,
                   SUM(CASE WHEN status='正常' THEN 1 ELSE 0 END) AS present_days
            FROM attendance
            WHERE user_id=%s AND month=%s
        """, (user_id, month))
        att = cursor.fetchone()
        total_days = att['total_days'] or 0
        present_days = att['present_days'] or 0
        attendance_rate = round((present_days / total_days * 100) if total_days else 0, 2)

        # 固定基本工资
        basic_salary = 8000 if u['role'] == 'employee' else 12000

        # 查询历史工资记录
        cursor.execute("""
            SELECT basic_salary, bonus, deductions
            FROM salaries
            WHERE user_id=%s AND month=%s
        """, (user_id, month))
        salary_record = cursor.fetchone()

        if salary_record:
            # 历史已结算
            bonus = salary_record['bonus']
            deductions = salary_record['deductions']
            total_salary = basic_salary + (bonus or 0) - (deductions or 0)
        else:
            if today >= last_date:
                # 月末或已过月份才结算工资
                bonus = 500 if attendance_rate == 100 else 0

                # ✅ 扣款按出勤率梯度（新规则）
                if attendance_rate >= 95:
                    deductions = 0
                elif attendance_rate >= 90:
                    deductions = basic_salary * 0.03
                elif attendance_rate >= 80:
                    deductions = basic_salary * 0.05
                elif attendance_rate >= 70:
                    deductions = basic_salary * 0.15
                elif attendance_rate >= 60:
                    deductions = basic_salary * 0.20
                elif attendance_rate >= 50:
                    deductions = basic_salary * 0.30
                elif attendance_rate >= 20:
                    deductions = basic_salary * 0.50
                else:  # < 20%
                    deductions = basic_salary * 0.80

                # total_salary 由数据库生成列计算
                total_salary = basic_salary + bonus - deductions

                # 写入数据库（不写 total_salary，MySQL 自动生成）
                cursor.execute("""
                    INSERT INTO salaries (user_id, month, basic_salary, bonus, deductions, pay_date)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE bonus=%s, deductions=%s
                """, (user_id, month, basic_salary, bonus, deductions, last_date,
                      bonus, deductions))
                db.commit()
            else:
                # 非月末未结算
                bonus = deductions = total_salary = '-'

        salary_list.append({
            'name': u['username'],
            'department': u['department_name'],
            'attendance_rate': attendance_rate,
            'base_salary': basic_salary,
            'bonus': bonus,
            'deductions': deductions,
            'total_salary': total_salary,
            'month': month,
            'pay_date': last_date
        })

    return render_template('admin/admin_salary.html', salary_list=salary_list, selected_month=month)

@app.route('/admin/employee_stats')
def admin_employee_stats():
    return render_template('admin/admin_employee_stats.html',
                           bg_image=url_for('static', filename='static/img/admin_employee_stats.jpg'))

@app.route('/api/admin/dept_attendance')
def api_dept_attendance():
    from datetime import datetime
    month = request.args.get('month', datetime.now().strftime('%Y-%m'))

    db = get_db()
    cursor = db.cursor()

    # 查询部门人员（员工+部门经理）
    cursor.execute("""
        SELECT u.user_id, u.username, d.department_name
        FROM users u
        LEFT JOIN departments d ON u.department_id=d.department_id
        WHERE u.role IN ('employee', 'admin')
    """)
    users = cursor.fetchall()

    # 按部门分组
    dept_users = {}
    for u in users:
        dept = u['department_name'] or '未分配'
        dept_users.setdefault(dept, []).append(u)

    result = []
    for dept_name, user_list in dept_users.items():
        total_rate = 0
        total_employees = len(user_list)
        present_employees = 0

        for u in user_list:
            user_id = u['user_id']

            # 查询本月签到记录
            cursor.execute("""
                SELECT COUNT(*) AS total_days,
                       SUM(CASE WHEN status='正常' THEN 1 ELSE 0 END) AS present_days
                FROM attendance
                WHERE user_id=%s AND month=%s
            """, (user_id, month))
            att = cursor.fetchone()
            total_days = att['total_days'] or 0
            present_days = att['present_days'] or 0

            attendance_rate = round((present_days / total_days * 100) if total_days else 0, 2)
            attendance_rate = float(attendance_rate)
            total_rate += attendance_rate

            if attendance_rate > 0:
                present_employees += 1  # 出勤率>0算出勤

        # 部门平均出勤率
        avg_rate = round(total_rate / total_employees, 2) if total_employees else 0
        result.append({
            'department': dept_name,
            'attendance_rate': avg_rate,
            'total_employees': total_employees,
            'present_employees': present_employees
        })

    return jsonify(result)


# 获取公告列表页面
@app.route('/admin/notice')
def admin_notice():
    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT n.notice_id, n.title, n.content, n.created_by, n.created_at, u.username 
        FROM notices n 
        JOIN users u ON n.created_by = u.user_id
        ORDER BY n.created_at DESC
    """)
    notices = cursor.fetchall()  # 获取所有公告
    # 渲染页面并传递已有公告
    return render_template('admin/admin_notice.html',
                           notices=notices,
                           bg_image=url_for('static', filename=''))

@app.route('/api/notice/list')
def notice_list():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT 
            n.notice_id, 
            n.title, 
            n.content, 
            n.created_at, 
            n.updated_at,
            n.created_by,
            n.updated_by,
            u1.username AS created_by_name,
            u2.username AS updated_by_name
        FROM notices n
        LEFT JOIN users u1 ON n.created_by = u1.user_id
        LEFT JOIN users u2 ON n.updated_by = u2.user_id
        ORDER BY n.created_at DESC
    """)
    notices = cursor.fetchall()

    result = []
    for n in notices:
        # 特殊处理考勤主管发布的公告
        created_by_name = n['created_by_name']
        if n['created_by'] == 0:  # 考勤主管的虚拟ID
            created_by_name = "考勤主管"

        updated_by_name = n['updated_by_name']
        if n['updated_by'] == 0:  # 考勤主管的虚拟ID
            updated_by_name = "考勤主管"

        result.append({
            "notice_id": n['notice_id'],
            "title": n['title'],
            "content": n['content'],
            "created_by": created_by_name,
            "created_at": n['created_at'].strftime("%Y-%m-%d %H:%M:%S"),
            "updated_by": updated_by_name if updated_by_name else "—",
            "updated_at": n['updated_at'].strftime("%Y-%m-%d %H:%M:%S") if n['updated_at'] else "—"
        })
    return jsonify(result)

# ====== 发布公告 ======
@app.route('/api/notice/add', methods=['POST'])
def add_notice():
    data = request.get_json()
    title = data.get('title', '公告')
    content = data.get('content')
    created_by = session.get('user_id')

    if not content:
        return jsonify({"success": False, "msg": "内容不能为空"}), 400

    cursor = mysql.connection.cursor()
    cursor.execute(
        "INSERT INTO notices (title, content, created_by) VALUES (%s, %s, %s)",
        (title, content, created_by)
    )
    mysql.connection.commit()
    notice_id = cursor.lastrowid

    cursor.execute("SELECT username FROM users WHERE user_id=%s", (created_by,))
    user = cursor.fetchone()
    created_name = user['username'] if user else '未知'

    return jsonify({
        "success": True,
        "notice": {
            "notice_id": notice_id,
            "title": title,
            "content": content,
            "created_by": created_name,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    })

# ====== 删除公告 ======
@app.route('/api/notice/delete/<int:notice_id>', methods=['DELETE'])
def delete_notice(notice_id):
    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM notices WHERE notice_id = %s", (notice_id,))
    mysql.connection.commit()
    return jsonify({"success": True})

@app.route('/api/notice/edit/<int:notice_id>', methods=['PUT'])
def edit_notice(notice_id):
    data = request.get_json()
    new_title = data.get('title', '公告')
    new_content = data.get('content')
    updated_by = session.get('user_id')  # 当前登录用户

    if not new_content:
        return jsonify({"status": "error", "msg": "内容不能为空"}), 400

    cursor = mysql.connection.cursor()

    # 查询原公告内容
    cursor.execute("SELECT title, content FROM notices WHERE notice_id=%s", (notice_id,))
    notice = cursor.fetchone()
    if not notice:
        return jsonify({"status": "error", "msg": "公告不存在"}), 404

    old_title = notice['title']
    old_content = notice['content']

    # 判断是否有实际修改
    if new_title == old_title and new_content == old_content:
        return jsonify({
            "status": "no_change",
            "msg": "当前未进行任何操作"
        }), 200

    # 有修改才更新
    cursor.execute("""
        UPDATE notices 
        SET title=%s, content=%s, updated_by=%s, updated_at=NOW() 
        WHERE notice_id=%s
    """, (new_title, new_content, updated_by, notice_id))
    mysql.connection.commit()

    # 查询修改人姓名
    cursor.execute("SELECT username FROM users WHERE user_id=%s", (updated_by,))
    user = cursor.fetchone()
    updated_name = user['username'] if user else '未知'

    return jsonify({
        "status": "success",
        "msg": "公告修改成功",
        "updated_by": updated_name,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })

# === 考勤主管 ===

@app.route('/supervisor/supervisor_main')
def supervisor_main():
    if session.get('role') != 'supervisor':
        return redirect(url_for('login_page'))
    return render_template('supervisor/supervisor_main.html', username=session.get('full_name'))

@app.route('/supervisor/home')
def supervisor_home():
    if session.get('role') != 'supervisor':
        return redirect(url_for('login_page'))
    return render_template('supervisor/supervisor_home.html', username=session.get('full_name'),
                           bg_image=url_for('static', filename='static/img/employee_home.jpg'))

@app.route('/supervisor/attendance/list')
def supervisor_attendance_list():
    return render_template('supervisor/supervisor_attendance_list.html',
                           bg_image=url_for('static', filename=''))

# ✅ 把查询逻辑提取成函数（供接口和导出共用）
def query_attendance(params):
    date_filter = params.get('date')
    mode = params.get('mode')
    field = params.get('field')
    value = params.get('value')
    low = params.get('low')
    high = params.get('high')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # 查询所有部门经理和普通员工（排除考勤主管）
    cursor.execute("""
        SELECT u.user_id, u.username, u.role, u.department_id, d.department_name
        FROM users u
        LEFT JOIN departments d ON u.department_id = d.department_id
        WHERE u.role IN ('admin', 'employee') AND u.username != 'supervisor'
    """)
    users = cursor.fetchall()

    # --- 查询当天已批准请假员工 ---
    leave_user_ids = set()
    if date_filter:
        cursor.execute("""
            SELECT user_id FROM leave_requests
            WHERE status='已批准'
              AND DATE(%s) BETWEEN DATE(start_date) AND DATE(end_date)
        """, (date_filter,))
        leave_rows = cursor.fetchall()
        leave_user_ids = {r['user_id'] for r in leave_rows}

    # --- 保证未请假员工生成缺勤记录 ---
    if date_filter:
        for u in users:
            if u['user_id'] not in leave_user_ids:
                generate_absent_record(u['user_id'], u['username'])

    # --- 查询 attendance 并格式化 ---
    query = """
        SELECT u.user_id, u.username, u.role, d.department_name,
               a.check_in, a.check_out, a.status
        FROM users u
        LEFT JOIN departments d ON u.department_id = d.department_id
        LEFT JOIN attendance a ON u.user_id = a.user_id AND a.attendance_date=%s
        WHERE u.role IN ('admin','employee') AND u.username != 'supervisor'
    """
    params_sql = [date_filter]

    # 查询模式处理
    if mode and field:
        if mode == 'exact' and value:
            if field in ['status', 'check_in', 'check_out']:
                query += f" AND a.{field}=%s"
            elif field in ['username', 'user_id']:
                query += f" AND u.{field}=%s"
            elif field in ['department_name']:
                query += f" AND d.{field}=%s"
            params_sql.append(value)
        elif mode == 'fuzzy' and value:
            if field in ['username', 'user_id']:
                query += f" AND u.{field} LIKE %s"
            elif field in ['department_name']:
                query += f" AND d.{field} LIKE %s"
            params_sql.append(f"%{value}%")
        elif mode == 'range' and low and high:
            start_dt = f"{date_filter} {low}"
            end_dt = f"{date_filter} {high}"
            if field == 'attendance_time':
                query += " AND ((a.check_in BETWEEN %s AND %s) AND (a.check_out BETWEEN %s AND %s))"
                params_sql.extend([start_dt, end_dt, start_dt, end_dt])
            elif field in ['check_in', 'check_out']:
                query += f" AND a.{field} BETWEEN %s AND %s"
                params_sql.extend([start_dt, end_dt])

    # 排序
    query += " ORDER BY d.department_name ASC, u.role ASC, u.username ASC"

    cursor.execute(query, tuple(params_sql))
    records = cursor.fetchall()
    cursor.close()

    # 当前时间
    now = datetime.now()
    noon_time = datetime.strptime(f"{date_filter} 12:00:00", "%Y-%m-%d %H:%M:%S")

    # 格式化结果
    result = []
    for r in records:
        if r['user_id'] in leave_user_ids:
            # 已请假显示 '-'
            result.append({
                'user_id': r['user_id'],
                'department_name': r['department_name'] or '-',
                'username': r['username'],
                'role': r['role'],
                'check_in': '-',
                'check_out': '-',
                'status': '-'
            })
        else:
            check_in_dt = r['check_in']
            check_out_dt = r['check_out']

            # 判断缺勤逻辑
            if check_in_dt:
                # 有签到，显示数据库状态
                status_text = r['status'] or '正常'
            else:
                # 没签到，根据当前时间判断
                if now > noon_time:
                    status_text = '缺勤'
                else:
                    status_text = '-'  # 早于12点未签到，不算缺勤

            result.append({
                'user_id': r['user_id'],
                'department_name': r['department_name'] or '-',
                'username': r['username'],
                'role': r['role'],
                'check_in': check_in_dt.strftime("%H:%M:%S") if check_in_dt else '-',
                'check_out': check_out_dt.strftime("%H:%M:%S") if check_out_dt else '-',
                'status': status_text
            })

    return result

# ✅ 查询接口
@app.route('/api/supervisor/attendance-list')
def api_supervisor_attendance_list():
    if 'user_id' not in session:
        return jsonify([]), 401
    params = request.args
    data = query_attendance(params)
    return jsonify(data)


# ✅ 导出接口（共用查询函数）
@app.route('/api/supervisor/attendance-export')
def export_attendance_csv():
    params = request.args
    records = query_attendance(params)

    def generate():
        header = ['员工编号','姓名','部门','角色','签到时间','签退时间','状态']
        yield ','.join(header) + '\n'
        for r in records:
            row = [
                str(r['user_id']),
                r['username'],
                r['department_name'] or '-',
                '部门经理' if r['role'] == 'admin' else '员工',
                r['check_in'] or '',
                r['check_out'] or '',
                r['status']
            ]
            yield ','.join(row) + '\n'

    return Response(generate(), mimetype='text/csv',
                    headers={"Content-Disposition": "attachment;filename=attendance.csv"})

@app.route('/supervisor/department', methods=['GET', 'POST'])
def supervisor_department():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    if request.method == 'POST':
        dept_name = request.form.get('deptName')
        manager_id = request.form.get('managerId')

        if dept_name and manager_id:
            # 1️⃣ 插入新部门并设置主管
            cursor.execute(
                "INSERT INTO departments (department_name, user_id) VALUES (%s, %s)",
                (dept_name, manager_id)
            )
            # 获取刚插入的部门ID
            cursor.execute("SELECT LAST_INSERT_ID() AS dept_id")
            new_dept_id = cursor.fetchone()['dept_id']

            # 2️⃣ 更新选中的用户为主管，角色变 admin，同时设置 department_id
            cursor.execute(
                "UPDATE users SET role='admin', department_id=%s WHERE user_id=%s",
                (new_dept_id, manager_id)
            )
            mysql.connection.commit()

        return redirect(url_for('supervisor_department'))

    # 查询所有部门及对应主管
    cursor.execute("""
        SELECT d.department_id, d.department_name, u.username AS manager_name
        FROM departments d
        LEFT JOIN users u ON d.user_id = u.user_id
    """)
    departments = cursor.fetchall()

    # 查询所有还没有担任主管的用户
    cursor.execute("""
        SELECT user_id, username 
        FROM users 
        WHERE user_id NOT IN (SELECT user_id FROM departments WHERE user_id IS NOT NULL)
    """)
    available_users = cursor.fetchall()

    # 🔹 查询未分配部门员工（department_id IS NULL）
    cursor.execute("SELECT user_id, username FROM users WHERE department_id IS NULL")
    unassigned_users = cursor.fetchall()

    cursor.close()

    return render_template(
        'supervisor/supervisor_department.html',
        departments=departments,
        users=available_users,
        unassigned_users=unassigned_users  # 传给模板用于显示“未分配部门”
    )

@app.route('/supervisor/department/add', methods=['POST'])
def add_department():
    dept_name = request.form.get('deptName')
    if not dept_name:
        return jsonify({'success': False, 'msg': '部门名称不能为空'})

    cursor = mysql.connection.cursor()
    cursor.execute("INSERT INTO departments (department_name) VALUES (%s)", (dept_name,))
    mysql.connection.commit()

    return redirect(url_for('supervisor_department'))

# 编辑部门
@app.route('/supervisor/department/edit/<int:dept_id>', methods=['POST'])
def edit_department(dept_id):
    dept_name = request.form.get('deptName')
    new_manager_id = request.form.get('managerId')

    cursor = mysql.connection.cursor()

    # 1️⃣ 找出当前部门原来的主管
    cursor.execute("SELECT user_id FROM users WHERE department_id=%s AND role='admin'", (dept_id,))
    old_manager = cursor.fetchone()

    # 2️⃣ 更新部门信息
    cursor.execute("""
        UPDATE departments SET department_name=%s, user_id=%s WHERE department_id=%s
    """, (dept_name, new_manager_id, dept_id))

    # 3️⃣ 如果原来有主管，且不是当前选择的新主管，则降为普通员工
    if old_manager and old_manager['user_id'] != int(new_manager_id):
        cursor.execute("""
            UPDATE users SET role='employee' WHERE user_id=%s
        """, (old_manager['user_id'],))

    # 4️⃣ 将新主管设置为 admin 并绑定到该部门
    cursor.execute("""
        UPDATE users SET role='admin', department_id=%s WHERE user_id=%s
    """, (dept_id, new_manager_id))

    mysql.connection.commit()
    cursor.close()

    return jsonify({'success': True, 'msg': '修改成功！'})

# 删除部门
@app.route('/supervisor/department/delete/<int:dept_id>', methods=['POST'])
def delete_department(dept_id):
    cursor = mysql.connection.cursor()

    # 解除该部门主管的关联
    cursor.execute("UPDATE users SET role='employee', department_id=NULL WHERE department_id=%s", (dept_id,))

    # 删除部门
    cursor.execute("DELETE FROM departments WHERE department_id=%s", (dept_id,))
    mysql.connection.commit()
    cursor.close()

    return jsonify({'success': True, 'msg': '部门已删除！'})

# 查看部门员工
@app.route('/supervisor/department/check_users/<dept_id>')
def supervisor_department_check_in_users(dept_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # 1️⃣ 判断部门类型（未分配 / 指定部门）
    if dept_id == 'unassigned':
        department_name = '暂时流转'
        cursor.execute("""
            SELECT user_id, username, role, gender, phone, email, department_id
            FROM users
            WHERE department_id IS NULL
        """)
        users = cursor.fetchall()
    else:
        dept_id = int(dept_id)
        # 当前部门名称
        cursor.execute("SELECT department_name FROM departments WHERE department_id=%s", (dept_id,))
        dept = cursor.fetchone()
        department_name = dept['department_name'] if dept else '未知部门'

        # 当前部门员工
        cursor.execute("""
            SELECT user_id, username, role, gender, phone, email, department_id
            FROM users
            WHERE department_id=%s
        """, (dept_id,))
        users = cursor.fetchall()

    # 2️⃣ 查询所有部门（排除“未分配部门”）
    cursor.execute("""
        SELECT department_id, department_name
        FROM departments
        WHERE department_name != '暂时流转'
    """)
    departments = cursor.fetchall()

    cursor.close()

    # 3️⃣ 返回模板并传递 departments（用于编辑弹窗下拉）
    return render_template(
        'supervisor/supervisor_department_check_in_users.html',
        users=users,
        department_name=department_name,
        departments=departments,
        dept_id=dept_id
    )

@app.route('/supervisor/edit_user/<int:user_id>', methods=['POST'])
def supervisor_edit_user(user_id):
    new_dept_id = request.form.get('dept_id')
    set_manager = request.form.get('set_manager', 'no')
    chosen_new_manager = request.form.get('new_manager_id')

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 1️⃣ 获取用户当前信息，同时获取部门名称
        cursor.execute("""
            SELECT u.role, u.department_id, u.username, d.department_name
            FROM users u
            LEFT JOIN departments d ON u.department_id = d.department_id
            WHERE u.user_id=%s
        """, (user_id,))
        user = cursor.fetchone()
        if not user:
            return jsonify({'success': False, 'msg': '用户不存在'})

        old_dept_id = user['department_id']
        old_role = user['role']
        is_current_admin = old_role == 'admin'
        username = user['username']
        old_dept_name = user['department_name'] or "暂时流转"  # 如果没部门就显示“未分配部门”

        # 2️⃣ 检查是否尝试移出未分配部门
        if (not new_dept_id or new_dept_id == '') and old_dept_id is None:
            return jsonify({'success': False, 'msg': f'{username} 暂时流转，无需移出部门'})

        # 3️⃣ 检查是否有实际修改
        if ((new_dept_id == '' or new_dept_id is None or int(new_dept_id) == old_dept_id) and
                set_manager == ('yes' if old_role == 'admin' else 'no')):
            role_name = "经理" if old_role == 'admin' else "员工"
            return jsonify(
                {'success': True, 'msg': f'{username} 现在已经是【{old_dept_name}】的 {role_name}，未做任何修改'})

        # 2️⃣ 如果用户是主管且被降级或更换部门
        if is_current_admin and old_dept_id:
            # 情况A: 被降级为普通员工
            if set_manager == 'no':
                if not chosen_new_manager:
                    # 需要选择新主管
                    cursor.execute("""
                                SELECT user_id, username
                                FROM users
                                WHERE role='employee' AND user_id != %s
                            """, (user_id,))
                    candidates = cursor.fetchall()

                    if not candidates:
                        return jsonify({
                            'success': False,
                            'msg': f'无法降级该经理 {username}，公司中没有其他员工可接任经理'
                        })

                    return jsonify({
                        'success': False,
                        'need_new_manager': True,
                        'candidates': candidates,
                        'msg': f'{username} 是部门经理，请先选择新的经理。'
                    })
                else:
                    # 设置新主管
                    cursor.execute("UPDATE users SET role='admin' WHERE user_id=%s", (chosen_new_manager,))
                    cursor.execute("UPDATE departments SET user_id=%s WHERE department_id=%s",
                                   (chosen_new_manager, old_dept_id))
                    cursor.execute("UPDATE users SET role='employee' WHERE user_id=%s", (user_id,))

            # 情况B: 调整到其他部门
            elif str(old_dept_id) != new_dept_id:
                if not chosen_new_manager:
                    # 需要选择新主管
                    cursor.execute("""
                                SELECT user_id, username
                                FROM users
                                WHERE role='employee' AND user_id != %s
                            """, (user_id,))
                    candidates = cursor.fetchall()

                    if not candidates:
                        return jsonify({
                            'success': False,
                            'msg': f'无法调整经理 {username} 的部门，公司中没有其他员工可接任经理'
                        })

                    return jsonify({
                        'success': False,
                        'need_new_manager': True,
                        'candidates': candidates,
                        'msg': f'{username} 是原部门经理，请先选择新的经理。'
                    })
                else:
                    # 替换原部门主管
                    cursor.execute("UPDATE users SET role='admin' WHERE user_id=%s", (chosen_new_manager,))
                    cursor.execute("UPDATE departments SET user_id=%s WHERE department_id=%s",
                                   (chosen_new_manager, old_dept_id))
                    cursor.execute("UPDATE users SET role='employee' WHERE user_id=%s", (user_id,))

        # 3️⃣ 更新用户部门
        if new_dept_id == '' or new_dept_id is None:
            cursor.execute("UPDATE users SET department_id=NULL WHERE user_id=%s", (user_id,))
        else:
            cursor.execute("UPDATE users SET department_id=%s WHERE user_id=%s", (int(new_dept_id), user_id))

        # 4️⃣ 如果选择设为经理
        if set_manager == 'yes' and new_dept_id:
            dept_int = int(new_dept_id)
            # 查找新部门现有经理
            cursor.execute("SELECT user_id FROM departments WHERE department_id=%s", (dept_int,))
            current_admin = cursor.fetchone()
            if current_admin and current_admin.get('user_id') and int(current_admin['user_id']) != int(user_id):
                # 降级原经理
                cursor.execute("UPDATE users SET role='employee' WHERE user_id=%s", (int(current_admin['user_id']),))
            # 提升为新经理
            cursor.execute("UPDATE users SET role='admin', department_id=%s WHERE user_id=%s", (dept_int, user_id))
            cursor.execute("UPDATE departments SET user_id=%s WHERE department_id=%s", (user_id, dept_int))
        elif set_manager == 'no':
            # 确保不是经理
            cursor.execute("UPDATE users SET role='employee' WHERE user_id=%s", (user_id,))

        mysql.connection.commit()
        return jsonify({'success': True, 'msg': '✅ 修改成功！'})

    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'msg': f'❌ 修改失败：{str(e)}'})
    finally:
        cursor.close()

@app.route('/supervisor/delete_user/<int:user_id>', methods=['POST'])
def supervisor_delete_user(user_id):
    action = request.form.get('action', 'delete')  # 'remove' 或 'delete'
    new_manager_id = request.form.get('new_manager_id')  # 新主管 ID（可能为空）
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        # 检查是否是部门主管
        cursor.execute("SELECT department_id FROM departments WHERE user_id=%s", (user_id,))
        dept = cursor.fetchone()

        if dept:  # 是主管
            dept_id = dept['department_id']

            if not new_manager_id:
                # 请求候选人列表（所有普通员工，不含自己）
                cursor.execute("""
                    SELECT user_id, username
                    FROM users
                    WHERE role='employee' AND user_id != %s
                """, (user_id,))
                candidates = cursor.fetchall()
                return jsonify({
                    'success': False,
                    'need_new_manager': True,
                    'candidates': candidates,
                    'msg': '该用户是部门经理，请先选择新的经理。'
                })
            else:
                # 已选新主管，更新部门主管
                cursor.execute("UPDATE departments SET user_id=%s WHERE department_id=%s", (new_manager_id, dept_id))
                cursor.execute("UPDATE users SET role='admin', department_id=%s WHERE user_id=%s",
                               (dept_id, new_manager_id))

                if action == 'remove':
                    # 原主管降级为普通员工，转到未分配部门
                    cursor.execute("UPDATE users SET role='employee', department_id=NULL WHERE user_id=%s", (user_id,))
                    msg = "✅ 已成功降级原经理并设置新经理"
                else:
                    # 原主管彻底删除
                    cursor.execute("UPDATE leave_requests SET approver_id=NULL WHERE approver_id=%s", (user_id,))
                    cursor.execute("UPDATE notices SET created_by=NULL WHERE created_by=%s", (user_id,))
                    cursor.execute("UPDATE notices SET updated_by=NULL WHERE updated_by=%s", (user_id,))
                    cursor.execute("DELETE FROM attendance WHERE user_id=%s", (user_id,))
                    cursor.execute("DELETE FROM leave_requests WHERE user_id=%s", (user_id,))
                    cursor.execute("DELETE FROM salaries WHERE user_id=%s", (user_id,))
                    cursor.execute("DELETE FROM users WHERE user_id=%s", (user_id,))
                    msg = "🗑️ 已彻底删除原经理并设置新经理"

                mysql.connection.commit()
                return jsonify({'success': True, 'msg': msg})

        # 非主管
        if action == 'remove':
            # 普通员工移出部门 → department_id=NULL，转入未分配部门
            cursor.execute("UPDATE users SET department_id=NULL WHERE user_id=%s", (user_id,))
            msg = "✅ 已将该员工移出部门（暂时流转）"
        else:
            # 普通员工彻底删除 → 删除该员工
            cursor.execute("UPDATE leave_requests SET approver_id=NULL WHERE approver_id=%s", (user_id,))
            cursor.execute("UPDATE notices SET created_by=NULL WHERE created_by=%s", (user_id,))
            cursor.execute("UPDATE notices SET updated_by=NULL WHERE updated_by=%s", (user_id,))
            cursor.execute("DELETE FROM attendance WHERE user_id=%s", (user_id,))
            cursor.execute("DELETE FROM leave_requests WHERE user_id=%s", (user_id,))
            cursor.execute("DELETE FROM salaries WHERE user_id=%s", (user_id,))
            cursor.execute("DELETE FROM users WHERE user_id=%s", (user_id,))
            msg = "🗑️ 已彻底删除该员工"

        mysql.connection.commit()
        return jsonify({'success': True, 'msg': msg})

    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'msg': f'❌ 操作失败：{e}'})
    finally:
        cursor.close()

@app.route('/supervisor/salary', methods=['GET'])
def supervisor_salary():
    supervisor_name = '考勤主管'

    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    first_date, last_date = month_date_range(month)
    today = date.today()

    # --- 获取查询参数 ---
    mode = request.args.get('mode', '')  # exact / fuzzy / range
    field = request.args.get('field', '')  # name / department / role / attendance_rate
    value = request.args.get('value', '').strip()
    low = request.args.get('low', '').strip()
    high = request.args.get('high', '').strip()

    # --- 查询员工/部门经理 ---
    query = """
        SELECT u.user_id, u.username, u.role, d.department_name
        FROM users u
        LEFT JOIN departments d ON u.department_id = d.department_id
        WHERE u.role IN ('employee', 'admin')
    """
    params = []

    filter_attendance = None  # 用于后续 Python 层过滤

    if mode and field:
        if mode in ['exact', 'fuzzy'] and field:
            if field == 'name':
                if value:
                    query += " AND u.username {} %s".format('=' if mode == 'exact' else 'LIKE')
                    params.append(value if mode == 'exact' else f"%{value}%")
            elif field == 'department':
                if value:
                    if mode == 'exact':
                        query += " AND d.department_name = %s"
                        params.append(value)
                    else:  # fuzzy
                        query += " AND d.department_name LIKE %s"
                        params.append(f"%{value}%")
                else:
                    # 查询值为空 → 只显示未分配部门
                    query += " AND (d.department_name IS NULL OR d.department_name = '')"
            elif field == 'role':
                if mode == 'exact' and value:
                    role_map = {'部门经理': 'admin', '员工': 'employee'}
                    db_role = role_map.get(value, value)
                    query += " AND u.role = %s"
                    params.append(db_role)

    elif field == 'role':
                # role 只能精准查询
                if mode == 'exact':
                    # 中文角色 → 数据库存储值映射
                    role_map = {
                        '部门经理': 'admin',
                        '员工': 'employee'
                    }
                    db_role = role_map.get(value, value)
                    query += " AND u.role = %s"
                    params.append(db_role)
    if mode == 'range' and field == 'attendance_rate' and low and high:
        try:
            low_val = float(low.strip().replace('%', ''))
            high_val = float(high.strip().replace('%', ''))
            filter_attendance = (low_val, high_val)
        except ValueError:
            filter_attendance = None
    # 排序
    query += " ORDER BY d.department_name, CASE WHEN u.role='admin' THEN 0 ELSE 1 END, u.username"

    db = get_db()
    cursor = db.cursor()
    cursor.execute(query, params)
    users = cursor.fetchall()

    salary_list = []

    for u in users:
        user_id = u['user_id']
        # 查询本月签到记录
        cursor.execute("""
            SELECT COUNT(*) AS total_days,
                   SUM(CASE WHEN status='正常' THEN 1 ELSE 0 END) AS present_days
            FROM attendance
            WHERE user_id=%s AND month=%s
        """, (user_id, month))
        att = cursor.fetchone()
        total_days = att['total_days'] or 0
        present_days = att['present_days'] or 0
        attendance_rate = round((present_days / total_days * 100) if total_days else 0, 2)

        # 基本工资固定
        basic_salary = 12000 if u['role'] == 'admin' else 8000

        # 查询历史工资
        cursor.execute("""
            SELECT basic_salary, bonus, deductions
            FROM salaries
            WHERE user_id=%s AND month=%s
        """, (user_id, month))
        salary_record = cursor.fetchone()

        if salary_record:
            # 历史已结算
            bonus = salary_record['bonus']
            deductions = salary_record['deductions']
            total_salary = basic_salary + (bonus or 0) - (deductions or 0)
        else:
            if today >= last_date:
                # 月末或过期月份结算工资
                bonus = 500 if attendance_rate == 100 else 0
                # ✅ 扣款按出勤率梯度
                if attendance_rate >= 95:
                    deductions = 0
                elif attendance_rate >= 90:
                    deductions = basic_salary * 0.03
                elif attendance_rate >= 80:
                    deductions = basic_salary * 0.05
                elif attendance_rate >= 70:
                    deductions = basic_salary * 0.15
                elif attendance_rate >= 60:
                    deductions = basic_salary * 0.20
                elif attendance_rate >= 50:
                    deductions = basic_salary * 0.30
                elif attendance_rate >= 20:
                    deductions = basic_salary * 0.50
                else:  # <19%
                    deductions = basic_salary * 0.80

                # total_salary 由生成列计算
                total_salary = basic_salary + bonus - deductions

                # 写入数据库，不写 total_salary
                cursor.execute("""
                    INSERT INTO salaries (user_id, month, basic_salary, bonus, deductions, pay_date)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE bonus=%s, deductions=%s
                """, (user_id, month, basic_salary, bonus, deductions, last_date,
                      bonus, deductions))
                db.commit()
            else:
                # 非月末未结算
                bonus = deductions = total_salary = '-'

        salary_list.append({
            'name': u['username'],
            'department': u['department_name'],
            'role': u['role'],
            'attendance_rate': attendance_rate,
            'base_salary': basic_salary,
            'bonus': bonus,
            'deductions': deductions,
            'total_salary': total_salary,
            'month': month,
            'pay_date': last_date
        })

    # --- 范围查询过滤 attendance_rate ---
    if filter_attendance:
        low_val, high_val = filter_attendance
        salary_list_copy = salary_list.copy()  # 先拷贝
        salary_list = []  # 再清空，准备放过滤后的
        for s in salary_list_copy:
            try:
                rate = float(str(s['attendance_rate']).replace('%', '').strip())
                if low_val - 0.01 <= rate <= high_val + 0.01:
                    salary_list.append(s)
            except ValueError:
                continue

    # 按部门分组
    from collections import defaultdict
    salary_by_department = defaultdict(list)
    for row in salary_list:
        dept = row['department'] or '-'  # 如果部门为 None 或空字符串，就显示“未分配部门”
        salary_by_department[dept].append(row)

    return render_template(
        'supervisor/supervisor_salary.html',
        selected_month=month,
        salary_by_department=salary_by_department,
        supervisor_name=supervisor_name,
        mode=mode,
        field=field,
        value=value,
        low=low,
        high=high
    )

@app.route('/supervisor/export_salary')
def export_salary():
    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    mode = request.args.get('mode', '')
    field = request.args.get('field', '')
    value = request.args.get('value', '').strip()
    low = request.args.get('low', '').strip()
    high = request.args.get('high', '').strip()

    db = get_db()
    cursor = db.cursor()

    # --- 查询所有员工/部门经理 ---
    query = """
        SELECT u.user_id, u.username, u.role, d.department_name
        FROM users u
        LEFT JOIN departments d ON u.department_id=d.department_id
        WHERE u.role IN ('employee','admin')
    """
    params = []

    if mode and field:
        if mode in ['exact', 'fuzzy']:
            if field == 'name' and value:
                query += " AND u.username {} %s".format("=" if mode=='exact' else "LIKE")
                params.append(value if mode=='exact' else f"%{value}%")
            elif field == 'department':
                if value:
                    query += " AND d.department_name {} %s".format("=" if mode=='exact' else "LIKE")
                    params.append(value if mode=='exact' else f"%{value}%")
                else:
                    query += " AND (d.department_name IS NULL OR d.department_name='')"
            elif field == 'role' and mode=='exact' and value:
                role_map = {'部门经理':'admin', '员工':'employee'}
                db_role = role_map.get(value, value)
                query += " AND u.role=%s"
                params.append(db_role)

    query += " ORDER BY d.department_name, CASE WHEN u.role='admin' THEN 0 ELSE 1 END, u.username"
    cursor.execute(query, params)
    users = cursor.fetchall()

    import csv
    from io import StringIO
    import urllib.parse

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['部门','姓名','角色','出勤率','基本工资','奖金','扣款','总工资','月份','发放日期'])

    today = date.today()
    first_date, last_date = month_date_range(month)

    for u in users:
        user_id = u['user_id']

        cursor.execute("""
            SELECT COUNT(*) AS total_days,
                   SUM(CASE WHEN status='正常' THEN 1 ELSE 0 END) AS present_days
            FROM attendance
            WHERE user_id=%s AND month=%s
        """, (user_id, month))
        att = cursor.fetchone()
        total_days = att['total_days'] or 0
        present_days = att['present_days'] or 0
        attendance_rate = round((present_days / total_days * 100) if total_days else 0, 2)

        basic_salary = 12000 if u['role']=='admin' else 8000

        cursor.execute("""
            SELECT basic_salary, bonus, deductions
            FROM salaries
            WHERE user_id=%s AND month=%s
        """, (user_id, month))
        salary_record = cursor.fetchone()

        if salary_record:
            bonus = salary_record['bonus']
            deductions = salary_record['deductions']
            total_salary = basic_salary + (bonus or 0) - (deductions or 0)
        else:
            if today >= last_date:
                bonus = 500 if attendance_rate==100 else 0
                if attendance_rate>=95:
                    deductions=0
                elif attendance_rate>=90:
                    deductions=basic_salary*0.03
                elif attendance_rate>=80:
                    deductions=basic_salary*0.05
                elif attendance_rate>=70:
                    deductions=basic_salary*0.15
                elif attendance_rate>=60:
                    deductions=basic_salary*0.20
                elif attendance_rate>=50:
                    deductions=basic_salary*0.30
                elif attendance_rate>=20:
                    deductions=basic_salary*0.50
                else:
                    deductions=basic_salary*0.80
                total_salary = basic_salary + bonus - deductions
            else:
                bonus=deductions=total_salary='-'

        # 筛选条件
        include = True
        if mode and field:
            if field == 'attendance_rate' and mode=='range' and low and high:
                try:
                    include = float(low) <= attendance_rate <= float(high)
                except:
                    include = True
            else:
                val = str(u.get({'name':'username','department':'department_name','role':'role'}.get(field,''),''))
                if mode=='exact' and value:
                    include = val.lower() == value.lower()
                elif mode=='fuzzy' and value:
                    include = value.lower() in val.lower()

        if include:
            writer.writerow([
                u['department_name'] or '暂时流转',  # 部门
                u['username'],  # 姓名
                '部门经理' if u['role'] == 'admin' else '员工',  # 角色
                f"{attendance_rate}%",  # 出勤率（带 %）
                basic_salary,  # 基本工资
                bonus,  # 奖金
                deductions,  # 扣款
                total_salary,  # 总工资
                month,  # 月份
                last_date  # 发放日期
            ])

    # ✅ 返回 CSV，处理中文文件名和 Excel BOM
    output.seek(0)
    filename = f"工资_{month}.csv"
    quoted_filename = urllib.parse.quote(filename)
    return Response(
        output.getvalue().encode('utf-8-sig'),
        mimetype='text/csv',
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quoted_filename}"}
    )

# 考勤主管查看所有部门经理的请假记录
@app.route('/supervisor/leave_approval')
def supervisor_leave_approval():
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return "无权限访问", 403  # 页面访问权限控制
    return render_template('supervisor/supervisor_leave_approval.html')

@app.route('/supervisor/leave_approval/data')
def supervisor_leave_data():
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return jsonify({'success': False, 'message': '无权限访问'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        query = """
            SELECT lr.leave_id, lr.leave_type, lr.start_date, lr.end_date, lr.reason, lr.status,
                   u.username AS employee_name, d.department_name, lr.reject_reason
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            JOIN departments d ON u.department_id = d.department_id
            WHERE lr.status IN ('待批准','已批准','拒绝')
              AND u.role = 'admin'  -- 只选部门经理
            ORDER BY lr.start_date DESC
        """
        cursor.execute(query)
        results = cursor.fetchall()

        leave_records = []
        for row in results:
            leave_records.append({
                'leave_id': row['leave_id'],
                'employee_name': row['employee_name'],
                'leave_type': row['leave_type'],
                'start_date': row['start_date'].strftime("%Y-%m-%d %H:%M:%S") if row['start_date'] else '',
                'end_date': row['end_date'].strftime("%Y-%m-%d %H:%M:%S") if row['end_date'] else '',
                'reason': row['reason'],
                'status': row['status'],
                'department_name': row['department_name'],
                'approver_name': '考勤主管',  # 固定写死
                'reject_reason': row.get('reject_reason') or '-'
            })

        return jsonify({'success': True, 'requests': leave_records})

    except Exception as e:
        return jsonify({'success': False, 'message': f'获取数据失败: {str(e)}'})
    finally:
        cursor.close()

# 考勤主管批准请假
@app.route('/supervisor/leave_approval/<int:leave_id>/approve', methods=['POST'])
def supervisor_approve_leave(leave_id):
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return jsonify({'success': False, 'message': '无权限操作'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 验证请假是否存在且为待批准
        cursor.execute("SELECT leave_id FROM leave_requests WHERE leave_id=%s AND status='待批准'", (leave_id,))
        if not cursor.fetchone():
            return jsonify({'success': False, 'message': '未找到请假申请或已处理'})

        # 更新状态为已批准，但 approver_id 保持 NULL
        cursor.execute("UPDATE leave_requests SET status='已批准' WHERE leave_id=%s", (leave_id,))
        mysql.connection.commit()
        return jsonify({'success': True, 'message': '请假已批准'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'操作失败: {str(e)}'})
    finally:
        cursor.close()

# 考勤主管批量批准请假
@app.route('/supervisor/leave_approval/batch_approve', methods=['POST'])
def supervisor_batch_approve_leave():
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return jsonify({'success': False, 'message': '无权限操作'})

    data = request.get_json()
    if not data or 'leave_ids' not in data:
        return jsonify({'success': False, 'message': '参数错误'})

    leave_ids = data['leave_ids']
    if not leave_ids:
        return jsonify({'success': False, 'message': '未选择请假申请'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 验证所有请假申请是否存在且为待批准状态
        placeholders = ','.join(['%s'] * len(leave_ids))
        cursor.execute(f"SELECT leave_id FROM leave_requests WHERE leave_id IN ({placeholders}) AND status='待批准'",
                       leave_ids)
        valid_requests = cursor.fetchall()

        if len(valid_requests) != len(leave_ids):
            return jsonify({'success': False, 'message': '部分请假申请不存在或已处理'})

        # 批量更新状态为已批准，approver_id 保持 NULL
        cursor.execute(f"UPDATE leave_requests SET status='已批准' WHERE leave_id IN ({placeholders})", leave_ids)
        mysql.connection.commit()

        return jsonify({'success': True, 'message': f'成功批准 {len(leave_ids)} 个请假申请'})

    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'操作失败: {str(e)}'})
    finally:
        cursor.close()

# 考勤主管拒绝请假
@app.route('/supervisor/leave_approval/<int:leave_id>/reject', methods=['POST'])
def supervisor_reject_leave(leave_id):
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return jsonify({'success': False, 'message': '无权限操作'})

    reject_reason = request.form.get('reject_reason')
    if not reject_reason:
        return jsonify({'success': False, 'message': '拒绝理由不能为空'})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute("SELECT leave_id FROM leave_requests WHERE leave_id=%s AND status='待批准'", (leave_id,))
        if not cursor.fetchone():
            return jsonify({'success': False, 'message': '未找到请假申请或已处理'})

        # 更新状态为拒绝，添加拒绝理由，但 approver_id 保持 NULL
        cursor.execute("UPDATE leave_requests SET status='拒绝', reject_reason=%s WHERE leave_id=%s",
                       (reject_reason, leave_id))
        mysql.connection.commit()
        return jsonify({'success': True, 'message': '请假已拒绝'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': f'操作失败: {str(e)}'})
    finally:
        cursor.close()

# 查询部门经理请假记录（支持模式/字段/值/时间范围）
@app.route('/supervisor/leave_approval/query', methods=['GET'])
def supervisor_leave_query():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 基础SQL
        sql = """
            SELECT lr.leave_id, lr.leave_type, lr.start_date, lr.end_date, lr.reason, lr.status,
                   u.username AS employee_name, d.department_name, lr.reject_reason
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            JOIN departments d ON u.department_id = d.department_id
            WHERE u.role='admin'
        """
        params = []

        # 获取查询参数
        mode = request.args.get('mode')
        field = request.args.get('field')
        value = request.args.get('value', '').strip()
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')

        # 精准/模糊查询
        if mode in ('exact', 'fuzzy') and field and value:
            if field == 'name':
                if mode == 'exact':
                    sql += " AND u.username=%s"
                    params.append(value)
                else:  # fuzzy
                    sql += " AND u.username LIKE %s"
                    params.append(f"%{value}%")
            elif field == 'department':
                if mode == 'exact':
                    sql += " AND d.department_name=%s"
                    params.append(value)
                else:
                    sql += " AND d.department_name LIKE %s"
                    params.append(f"%{value}%")
            elif field == 'leave_type':
                sql += " AND lr.leave_type=%s"
                params.append(value)
            elif field == 'status':
                sql += " AND lr.status=%s"
                params.append(value)

        # 范围查询（请假时间）
        elif mode == 'range' and field == 'leave_date':
            if start_date:
                sql += " AND lr.start_date >= %s"
                params.append(start_date)
            if end_date:
                sql += " AND lr.end_date <= %s"
                params.append(end_date)

        sql += " ORDER BY lr.start_date DESC"

        cursor.execute(sql, params)
        results = cursor.fetchall()

        leave_records = []
        for row in results:
            leave_records.append({
                'leave_id': row['leave_id'],
                'employee_name': row['employee_name'],
                'leave_type': row['leave_type'],
                'start_date': row['start_date'].strftime("%Y-%m-%d %H:%M:%S") if row['start_date'] else '',
                'end_date': row['end_date'].strftime("%Y-%m-%d %H:%M:%S") if row['end_date'] else '',
                'reason': row['reason'],
                'status': row['status'],
                'department_name': row['department_name'],
                'approver_name': '考勤主管',
                'reject_reason': row.get('reject_reason') or '-'
            })

        return jsonify({'success': True, 'requests': leave_records})
    except Exception as e:
        return jsonify({'success': False, 'message': f'查询失败: {str(e)}'})
    finally:
        cursor.close()


@app.route('/supervisor/leave_approval/export')
def supervisor_leave_export():
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return "无权限访问", 403

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        sql = """
            SELECT lr.leave_id, lr.leave_type, lr.start_date, lr.end_date, lr.reason, lr.status,
                   u.username AS employee_name, d.department_name, lr.reject_reason
            FROM leave_requests lr
            JOIN users u ON lr.user_id = u.user_id
            JOIN departments d ON u.department_id = d.department_id
            WHERE u.role='admin'
        """
        params = []

        # 支持前端查询参数
        mode = request.args.get('mode')
        field = request.args.get('field')
        value = request.args.get('value', '').strip()
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')

        if mode in ('exact', 'fuzzy') and field and value:
            if field == 'name':
                sql += " AND u.username LIKE %s" if mode=='fuzzy' else " AND u.username=%s"
                params.append(f"%{value}%" if mode=='fuzzy' else value)
            elif field == 'department':
                sql += " AND d.department_name LIKE %s" if mode=='fuzzy' else " AND d.department_name=%s"
                params.append(f"%{value}%" if mode=='fuzzy' else value)
            elif field == 'leave_type':
                sql += " AND lr.leave_type=%s"
                params.append(value)
            elif field == 'status':
                sql += " AND lr.status=%s"
                params.append(value)
        elif mode=='range' and field=='leave_date':
            if start_date:
                sql += " AND lr.start_date >= %s"
                params.append(start_date)
            if end_date:
                sql += " AND lr.end_date <= %s"
                params.append(end_date)

        sql += " ORDER BY lr.start_date DESC"
        cursor.execute(sql, params)
        results = cursor.fetchall()

        si = StringIO()
        writer = csv.writer(si)
        writer.writerow(['请假人','部门','请假类型','开始时间','结束时间','理由','状态','审批人','备注'])
        for row in results:
            writer.writerow([
                row['employee_name'],
                row['department_name'] or '-',
                row['leave_type'],
                row['start_date'].strftime("%Y-%m-%d %H:%M:%S") if row['start_date'] else '',
                row['end_date'].strftime("%Y-%m-%d %H:%M:%S") if row['end_date'] else '',
                row['reason'],
                row['status'],
                '考勤主管',
                row.get('reject_reason') or '-'
            ])
        output = make_response(si.getvalue())
        output.headers["Content-Disposition"] = f"attachment; filename=leave_records_{date.today()}.csv"
        output.headers["Content-type"] = "text/csv"
        return output

    except Exception as e:
        return f"导出失败: {str(e)}", 500
    finally:
        cursor.close()

@app.route('/supervisor/admin_stats')
def supervisor_admin_stats():
    return render_template('supervisor/supervisor_admin_stats.html', username=session.get('full_name'),
                           bg_image=url_for('static', filename='static/img/admin_employee_stats.jpg'))

@app.route('/api/supervisor/dept_attendance')
def api_supervisor_dept_attendance():
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return jsonify({'error': '无权限访问'}), 403

    month = request.args.get('month', datetime.now().strftime('%Y-%m'))

    db = get_db()
    cursor = db.cursor()

    # 查询部门人员（员工+部门经理，不包含 supervisor 自己）
    cursor.execute("""
        SELECT u.user_id, u.username, d.department_name
        FROM users u
        LEFT JOIN departments d ON u.department_id=d.department_id
        WHERE u.role IN ('employee','admin')
    """)
    users = cursor.fetchall()

    # 按部门分组
    dept_users = {}
    for u in users:
        dept = u['department_name'] or '未分配'
        dept_users.setdefault(dept, []).append(u)

    result = []
    for dept_name, user_list in dept_users.items():
        total_rate = 0
        total_employees = len(user_list)
        present_employees = 0

        for u in user_list:
            user_id = u['user_id']

            cursor.execute("""
                SELECT COUNT(*) AS total_days,
                       SUM(CASE WHEN status='正常' THEN 1 ELSE 0 END) AS present_days
                FROM attendance
                WHERE user_id=%s AND month=%s
            """, (user_id, month))
            att = cursor.fetchone()
            total_days = att['total_days'] or 0
            present_days = att['present_days'] or 0

            attendance_rate = round((present_days / total_days * 100) if total_days else 0, 2)
            attendance_rate = float(attendance_rate)
            total_rate += attendance_rate

            if attendance_rate > 0:
                present_employees += 1

        avg_rate = round(total_rate / total_employees, 2) if total_employees else 0
        result.append({
            'department': dept_name,
            'attendance_rate': avg_rate,
            'total_employees': total_employees,
            'present_employees': present_employees
        })

    return jsonify(result)

@app.route('/api/supervisor/attendance_status')
def api_attendance_status():
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return jsonify({'error': '无权限访问'}), 403

    month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT 
            SUM(CASE WHEN status='正常' THEN 1 ELSE 0 END) AS normal,
            SUM(CASE WHEN status='迟到' THEN 1 ELSE 0 END) AS late,
            SUM(CASE WHEN status='早退' THEN 1 ELSE 0 END) AS early,
            SUM(CASE WHEN status='缺勤' THEN 1 ELSE 0 END) AS absent
        FROM attendance
        WHERE month=%s
    """, (month,))
    data = cursor.fetchone()
    return jsonify({
        'normal': data['normal'] or 0,
        'late': data['late'] or 0,
        'early': data['early'] or 0,
        'absent': data['absent'] or 0
    })

@app.route('/api/supervisor/attendance_bonus')
def api_attendance_bonus():
    if 'user_id' not in session or session.get('role') != 'supervisor':
        return jsonify({'error': '无权限访问'}), 403

    month = request.args.get('month', datetime.now().strftime('%Y-%m'))

    db = get_db()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    # 查询每个员工的工资和出勤率
    cursor.execute("""
        SELECT s.user_id, u.username AS name,
               s.bonus, s.deductions,
               IFNULL((
                   SELECT ROUND(SUM(CASE WHEN status='正常' THEN 1 ELSE 0 END) / COUNT(*) * 100,2)
                   FROM attendance a
                   WHERE a.user_id = s.user_id AND DATE_FORMAT(a.attendance_date, '%%Y-%%m') = %s
               ), 0) AS attendance_rate
        FROM salaries s
        JOIN users u ON s.user_id = u.user_id
        WHERE s.month = %s
    """, (month, month))

    data = cursor.fetchall()
    cursor.close()

    return jsonify(data)

# ===== 页面路由 =====
@app.route('/supervisor/notice')
def supervisor_notice():
    if session.get('role') != "supervisor":
        return "未授权", 401
    return render_template('supervisor/supervisor_notice.html')

# ===== 获取公告列表 =====
@app.route('/api/supervisor/notice/list', methods=['GET'])
def supervisor_notice_list():
    if session.get('role') != "supervisor":
        return jsonify({"success": False, "msg": "未授权"}), 401

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cursor.execute("""
            SELECT n.notice_id, n.title, n.content, n.created_by, n.created_at, 
                   n.updated_by, n.updated_at,
                   u1.username AS created_name,
                   u2.username AS updated_name
            FROM notices n
            LEFT JOIN users u1 ON n.created_by = u1.user_id
            LEFT JOIN users u2 ON n.updated_by = u2.user_id
            ORDER BY n.created_at DESC
        """)
        notices = cursor.fetchall()

        # 特殊处理考勤主管发布的公告
        for n in notices:
            if n['created_by'] == 0:
                n['created_name'] = "考勤主管"
            if n['updated_by'] == 0:
                n['updated_name'] = "考勤主管"
            # 格式化时间
            if n['created_at']:
                n['created_at'] = n['created_at'].strftime("%Y-%m-%d %H:%M:%S")
            if n['updated_at']:
                n['updated_at'] = n['updated_at'].strftime("%Y-%m-%d %H:%M:%S")
            else:
                n['updated_at'] = ""

        return jsonify({"success": True, "data": notices})
    except Exception as e:
        return jsonify({"success": False, "msg": f"获取公告列表失败: {str(e)}"}), 500


# ===== 新增公告 =====
@app.route('/api/supervisor/notice/add', methods=['POST'])
def supervisor_notice_add():
    if session.get('role') != "supervisor":
        return jsonify({"success": False, "msg": "未授权"}), 401

    data = request.get_json()
    title = data.get('title')
    content = data.get('content')

    if not title or not content:
        return jsonify({"success": False, "msg": "标题和内容不能为空"}), 400

    created_by = 0  # 考勤主管虚拟ID

    cursor = mysql.connection.cursor()
    try:
        # 临时禁用外键检查
        cursor.execute("SET FOREIGN_KEY_CHECKS=0")

        cursor.execute(
            "INSERT INTO notices (title, content, created_by) VALUES (%s, %s, %s)",
            (title, content, created_by)
        )
        mysql.connection.commit()

        # 重新启用外键检查
        cursor.execute("SET FOREIGN_KEY_CHECKS=1")

        return jsonify({"success": True, "msg": "公告添加成功"})
    except Exception as e:
        # 确保重新启用外键检查
        cursor.execute("SET FOREIGN_KEY_CHECKS=1")
        mysql.connection.commit()
        return jsonify({"success": False, "msg": f"添加失败: {str(e)}"}), 500

# ===== 编辑公告 =====
@app.route('/api/supervisor/notice/edit/<int:notice_id>', methods=['PUT'])
def supervisor_notice_edit(notice_id):
    if session.get('role') != "supervisor":
        return jsonify({"success": False, "msg": "未授权"}), 401

    data = request.get_json()
    title = data.get('title')
    content = data.get('content')

    if not title or not content:
        return jsonify({"success": False, "msg": "标题和内容不能为空"}), 400

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # 获取原始公告
        cursor.execute("SELECT title, content FROM notices WHERE notice_id = %s", (notice_id,))
        notice = cursor.fetchone()
        if not notice:
            return jsonify({"success": False, "msg": "公告不存在"}), 404

        # 判断是否有修改
        if notice['title'] == title and notice['content'] == content:
            return jsonify({"success": False, "msg": "当前未进行任何操作！"}), 200

        # 临时禁用外键检查
        cursor.execute("SET FOREIGN_KEY_CHECKS=0")

        # 更新公告
        cursor.execute("""
            UPDATE notices
            SET title=%s, content=%s, updated_by=%s
            WHERE notice_id=%s
        """, (title, content, 0, notice_id))  # 0是考勤主管虚拟ID
        mysql.connection.commit()

        # 重新启用外键检查
        cursor.execute("SET FOREIGN_KEY_CHECKS=1")

        # 获取修改时间
        cursor.execute("SELECT updated_at FROM notices WHERE notice_id=%s", (notice_id,))
        updated = cursor.fetchone()
        updated_at = updated['updated_at'].strftime("%Y-%m-%d %H:%M:%S") if updated else ""

        return jsonify({
            "success": True,
            "msg": "公告更新成功",
            "updated_by": "考勤主管",
            "updated_at": updated_at
        })

    except Exception as e:
        cursor.execute("SET FOREIGN_KEY_CHECKS=1")
        mysql.connection.commit()
        print("更新公告错误:", str(e))
        return jsonify({"success": False, "msg": f"更新失败: {str(e)}"}), 500

# ===== 删除公告 =====
@app.route('/api/supervisor/notice/delete/<int:notice_id>', methods=['DELETE'])
def supervisor_notice_delete(notice_id):
    if session.get('role') != "supervisor":
        return jsonify({"success": False, "msg": "未授权"}), 401

    cursor = mysql.connection.cursor()
    try:
        cursor.execute("DELETE FROM notices WHERE notice_id=%s", (notice_id,))
        mysql.connection.commit()
        return jsonify({"success": True, "msg": "公告删除成功"})
    except Exception as e:
        return jsonify({"success": False, "msg": f"删除失败: {str(e)}"}), 500

# === 登录页面 ===
@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login_page():
    message = ''
    if request.method == 'POST':
        username = request.form.get('username')  # 页面输入框name
        password = request.form.get('password')

        # 查询数据库用户
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = cursor.fetchone()
        cursor.close()

        if not user:
            message = '用户不存在'
            return render_template('login.html', message=message)

        # 仅密码登录
        if password and password == user['password']:
            session['user_id'] = user['user_id']
            session['username'] = user['username']
            session['role'] = user['role']
            if user['role'] == 'employee':
                return redirect(url_for('employee_home'))
            elif user['role'] == 'admin':
                return redirect(url_for('admin_home'))
            else:
                return redirect(url_for('login_page'))

        message = '密码错误'

    return render_template('login.html', message=message)

# 发送验证码（登录用户 / 忘记密码）
@app.route('/send_sms_code', methods=['POST'])
def send_sms_code():
    phone = request.form.get('phone')
    purpose = request.form.get('purpose')  # 'register' / 'login' / 'forgot'

    if not phone:
        return jsonify({"success": False, "msg": "请输入手机号"})

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM users WHERE phone=%s", (phone,))
    user = cursor.fetchone()
    cursor.close()

    # 根据用途判断手机号状态
    if purpose in ['login', 'forgot']:
        if not user:
            return jsonify({"success": False, "msg": "手机号未注册"})
        if user['role'] == 'supervisor':
            return jsonify({"success": False, "msg": "考勤主管账号不能使用验证码登录"})
    elif purpose == 'register':
        if user:
            return jsonify({"success": False, "msg": "手机号已注册"})

    # 生成验证码
    import random
    from datetime import datetime

    code = str(random.randint(100000, 999999))
    # 保存到 session
    session['sms_code'] = code
    session['sms_phone'] = phone
    session['sms_purpose'] = purpose
    session['sms_time'] = int(datetime.now().timestamp())  # 保存发送时间戳

    return jsonify({"success": True, "msg": f"验证码：{code}"})

# 修改密码（已登录用户）
@app.route('/change_password', methods=['GET', 'POST'])
def change_password():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))

    message = ''

    if request.method == 'POST':
        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        # 1️⃣ 两次输入是否一致
        if new_password != confirm_password:
            message = '两次输入的密码不一致'
        # 2️⃣ 新密码不能与旧密码相同
        elif new_password == old_password:
            message = '新密码不能与旧密码相同'
        # 3️⃣ 密码格式检查
        elif (len(new_password) < 8 or
              not re.search(r'[A-Z]', new_password) or
              not re.search(r'[a-z]', new_password) or
              not re.search(r'\d', new_password) or
              not re.search(r'[!@#$%^&*(),.?":{}|<>]', new_password)):
            message = '密码长度应大于8位，且必须包含大小写字母、数字、特殊字符'
        else:
            # 4️⃣ 校验旧密码
            user_id = session['user_id']
            cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
            cursor.execute("SELECT password FROM users WHERE user_id=%s", (user_id,))
            user = cursor.fetchone()

            if not user:
                message = '用户不存在'
            elif user['password'] != old_password:
                message = '旧密码错误'
            else:
                # 5️⃣ 更新密码
                cursor.execute(
                    "UPDATE users SET password=%s WHERE user_id=%s",
                    (new_password, user_id)
                )
                mysql.connection.commit()
                cursor.close()
                session.clear()  # 修改成功后清空 session
                return redirect(url_for('login_page'))  # 修改成功跳转登录页

            cursor.close()

    return render_template('change_password.html', message=message)

# 忘记密码（手机号 + 验证码修改密码）
@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password_page():
    message = ''
    if request.method == 'POST':
        phone = request.form.get('phone')
        code = request.form.get('code')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        # 1️⃣ 检查两次密码是否一致
        if new_password != confirm_password:
            message = '两次输入密码不一致'
            return render_template('forgot_password.html', message=message)

        # 2️⃣ 检查验证码是否存在
        sms_code = session.get('sms_code')
        sms_phone = session.get('sms_phone')
        sms_purpose = session.get('sms_purpose')
        sms_time = session.get('sms_time')

        if not sms_code or not sms_phone or not sms_purpose or not sms_time:
            message = '请先发送验证码'
            return render_template('forgot_password.html', message=message)

        # 3️⃣ 检查验证码用途是否正确
        if sms_purpose != 'forgot':
            message = '验证码用途不正确，请重新发送'
            return render_template('forgot_password.html', message=message)

        # 4️⃣ 判断验证码是否过期（5分钟 = 300秒）
        if int(datetime.now().timestamp()) - sms_time > 300:
            message = '验证码已过期，请重新发送'
            session.pop('sms_code', None)
            session.pop('sms_phone', None)
            session.pop('sms_purpose', None)
            session.pop('sms_time', None)
            return render_template('forgot_password.html', message=message)

        # 5️⃣ 检查手机号是否一致
        if sms_phone != phone:
            message = '手机号与接收验证码的手机号不一致'
            return render_template('forgot_password.html', message=message)

        # 6️⃣ 检查验证码是否正确
        if sms_code != code:
            message = '验证码错误'
            return render_template('forgot_password.html', message=message)

        # 7️⃣ 查询用户信息
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT password FROM users WHERE phone=%s", (phone,))
        user = cursor.fetchone()
        if not user:
            cursor.close()
            message = '该手机号未注册'
            return render_template('forgot_password.html', message=message)

        old_password = user['password']

        # 8️⃣ 判断新密码是否与旧密码相同
        if new_password == old_password:
            cursor.close()
            message = '新密码不能与旧密码相同'
            return render_template('forgot_password.html', message=message)

        # 9️⃣ 更新密码
        cursor.execute("UPDATE users SET password=%s WHERE phone=%s", (new_password, phone))
        mysql.connection.commit()
        cursor.close()

        # 清除验证码信息
        session.pop('sms_code', None)
        session.pop('sms_phone', None)
        session.pop('sms_purpose', None)
        session.pop('sms_time', None)

        # 判断跳转路径
        if 'user_id' in session:
            # 如果用户已登录（从修改密码页面跳转过来），跳转到对应的首页
            user_role = session.get('user_role')
            if user_role == 'employee':
                return redirect(url_for('employee_home'))
            elif user_role == 'admin':
                return redirect(url_for('admin_home'))
            elif user_role == 'supervisor':
                return redirect(url_for('supervisor_home'))
            else:
                return redirect(url_for('login_page'))
        else:
            # 如果用户未登录（从首页忘记密码跳转过来），跳转到登录页
            return redirect(url_for('login_page'))

    return render_template('forgot_password.html', message=message)

@app.route('/register', methods=['GET', 'POST'])
def register():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # 拉取部门列表
    cursor.execute("SELECT department_id, department_name FROM departments")
    departments = cursor.fetchall()

    if request.method == 'POST':
        data = request.get_json() or request.form
        phone = (data.get('phone') or '').strip()
        password = (data.get('password') or '').strip()  # 明文密码
        username = (data.get('username') or '').strip()
        gender = data.get('gender')
        email = (data.get('email') or '').strip()
        department_id = data.get('department_id')
        sms_code = (data.get('sms_code') or '').strip()

        # 验证必填项
        if not phone or not password or not username or not department_id or not sms_code:
            return jsonify({"success": False, "msg": "请填写必填项"})

        # 🔹 验证验证码
        if session.get('sms_phone') != phone or session.get('sms_code') != sms_code or session.get('sms_purpose') != 'register':
            return jsonify({"success": False, "msg": "验证码错误或已过期"})
        # 可选：验证码有效期 5 分钟
        import time
        if int(time.time()) - session.get('sms_time',0) > 300:
            return jsonify({"success": False, "msg": "验证码已过期"})

        # 检查手机号是否已注册
        cursor.execute("SELECT * FROM users WHERE phone=%s", (phone,))
        if cursor.fetchone():
            return jsonify({"success": False, "msg": "手机号已注册"})

        # 🔹 明文存储密码，不加密
        hashed_password = password  # 这里直接存明文

        # 插入用户
        cursor.execute("""
            INSERT INTO users (username, gender, phone, password, role, department_id, email)
            VALUES (%s, %s, %s, %s, 'employee', %s, %s)
        """, (username, gender, phone, hashed_password, department_id, email))
        mysql.connection.commit()
        cursor.close()

        # 清空 session 中验证码
        session.pop('sms_code', None)
        session.pop('sms_phone', None)
        session.pop('sms_purpose', None)
        session.pop('sms_time', None)

        return jsonify({"success": True, "msg": "注册成功"})

    return render_template('register.html', departments=departments)

# === 登出 ===
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))


if __name__ == '__main__':
    app.run(debug=True)

