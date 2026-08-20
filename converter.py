import asyncio
import subprocess
import logging

async def convert_to_circle(input_path: str, output_path: str) -> str:
    """
    Конвертирует любое видео в квадрат 1:1, сжимает до 640x640,
    обрезает максимум до 60 секунд и кодирует в MP4 (h264/aac) для Telegram Video Note.
    """
    cmd = [
        'ffmpeg', '-y',
        '-i', input_path,
        '-t', '60',  # Ограничение по длительности в 60 секунд
        '-vf', "crop='min(iw\,ih)':'min(iw\,ih)',scale=640:640",  # Квадратный кроп из центра + ресайз
        '-c:v', 'libx264',
        '-preset', 'ultrafast',  # Скоростная обработка
        '-crf', '26',
        '-c:a', 'aac',
        '-b:a', '128k',
        '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart',
        output_path
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        logging.error(f"FFmpeg error: {stderr.decode()}")
        raise Exception("Ошибка при конвертации видео с помощью FFmpeg")

    return output_path