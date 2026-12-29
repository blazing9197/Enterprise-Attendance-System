# e:\Subject\Web\Project\企业考勤管理系统\save_code_to_docx.py
import os
from docx import Document

# 要保存的目标文件
docx_path = "e:\Subject\Web\Project\企业考勤管理系统\code.docx"

# 创建一个新的Word文档
doc = Document()
doc.add_heading('企业考勤管理系统代码', 0)


# 读取单个文件并添加到文档中
def add_file_to_doc(file_path, title):
    try:
        doc.add_heading(title, level=1)
        doc.add_paragraph(f'文件路径: {file_path}')

        # 读取文件内容
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # 添加代码（作为纯文本）
        doc.add_paragraph('代码内容:')
        doc.add_paragraph(content)
        doc.add_paragraph()  # 添加空行
        print(f'已添加文件: {file_path}')
    except Exception as e:
        doc.add_paragraph(f'读取文件失败: {str(e)}')
        print(f'读取文件失败: {file_path}, 错误: {str(e)}')


# 读取文件夹中的所有文件并添加到文档中
def add_folder_to_doc(folder_path, folder_name):
    doc.add_heading(folder_name, level=1)
    doc.add_paragraph(f'文件夹路径: {folder_path}')

    for root, dirs, files in os.walk(folder_path):
        for file in files:
            file_path = os.path.join(root, file)
            # 计算相对路径作为标题
            relative_path = os.path.relpath(file_path, folder_path)
            add_file_to_doc(file_path, f'{folder_name} - {relative_path}')


# 主函数
def main():
    # 添加app.py
    add_file_to_doc("e:\Subject\Web\Project\企业考勤管理系统\\app.py", "app.py")

    # 添加config.py
    add_file_to_doc("e:\Subject\Web\Project\企业考勤管理系统\config.py", "config.py")

    # 添加static文件夹
    add_folder_to_doc("e:\Subject\Web\Project\企业考勤管理系统\static", "static文件夹")

    # 添加templates文件夹
    add_folder_to_doc("e:\Subject\Web\Project\企业考勤管理系统\\templates", "templates文件夹")

    # 保存文档
    doc.save(docx_path)
    print(f'所有代码已成功保存到: {docx_path}')


if __name__ == "__main__":
    main()