import os
import uuid
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from PIL import Image
from docx import Document
from fpdf import FPDF

app = FastAPI(
    title="API для конвертации файлов",
    description="Сервис для перевода DOCX в PDF и конвертации PNG <-> JPEG"
)

UPLOAD_DIR = "uploads"
CONVERTED_DIR = "converted"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(CONVERTED_DIR, exist_ok=True)

def docx_to_pdf_pure(input_path: str, output_path: str):
    doc = Document(input_path)
    pdf = FPDF()
    pdf.add_page()
    # Подключаем системный шрифт Arial из Windows для поддержки кириллицы
    font_path = r"C:\Windows\Fonts\arial.ttf"
    if os.path.exists(font_path):
        pdf.add_font("Arial", "", font_path)
        pdf.set_font("Arial", size=12)
    else:
        pdf.set_font("Helvetica", size=12)

    for para in doc.paragraphs:
        if para.text.strip():
            pdf.multi_cell(0, 8, text=para.text)
            pdf.ln(2)
    pdf.output(output_path)

@app.post("/convert", summary="Загрузить и конвертировать файл")
async def convert_file(
    file: UploadFile = File(..., description="Выберите файл (DOCX, PNG или JPEG)"),
    target_format: str = Form(..., description="В какой формат перевести: pdf, png или jpeg")
):
    target_format = target_format.lower().strip()
    filename = file.filename
    ext = os.path.splitext(filename)[1].lower()

    allowed_conversions = {
        ".docx": ["pdf"],
        ".png": ["jpeg", "jpg"],
        ".jpg": ["png"],
        ".jpeg": ["png"]
    }

    if ext not in allowed_conversions:
        raise HTTPException(
            status_code=400,
            detail=f"Формат '{ext}' не поддерживается. Загрузите DOCX, PNG или JPEG."
        )

    if target_format not in allowed_conversions[ext]:
        raise HTTPException(
            status_code=400,
            detail=f"Нельзя перевести {ext} в {target_format}. Доступно: {allowed_conversions[ext]}"
        )

    file_id = str(uuid.uuid4())[:8]
    input_path = os.path.join(UPLOAD_DIR, f"{file_id}{ext}")
    output_filename = f"{file_id}.{target_format}"
    output_path = os.path.join(CONVERTED_DIR, output_filename)

    with open(input_path, "wb") as buffer:
        buffer.write(await file.read())

    try:
        if ext == ".docx" and target_format == "pdf":
            docx_to_pdf_pure(input_path, output_path)
        else:
            with Image.open(input_path) as img:
                if target_format in ["jpeg", "jpg"]:
                    img = img.convert("RGB")
                img.save(output_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при конвертации: {str(e)}")

    return {
        "status": "success",
        "message": "Файл успешно сконвертирован",
        "file_id": output_filename,
        "download_url": f"/download/{output_filename}"
    }

@app.get("/download/{file_id}", summary="Скачать готовый файл")
async def download_file(file_id: str):
    file_path = os.path.join(CONVERTED_DIR, file_id)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Файл с таким идентификатором не найден")
    
    return FileResponse(path=file_path, filename=file_id)
