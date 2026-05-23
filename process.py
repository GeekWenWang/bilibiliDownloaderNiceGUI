# 对下载的内容进行合并处理
import os
from os import path
import settings


def merge_video(video, audio, output):
    """将视频和音频合并成一个文件"""
    command = (
        f'ffmpeg -y -i "{video}" -i "{audio}" '
        f'-map 0:v:0 -map 1:a:0 -c copy -movflags +faststart "{output}"'
    )
    if os.system(command) == 0:
        print("Process: 文件合并完成: ", output)
        return True
    else:
        print("Process: 文件合并失败: ", command)
        return False


def auto_merge(filepath, delete=settings.autodelete):
    """自动合并视频和音频文件"""
    if filepath.endswith("_video.m4s"):
        audio_path = filepath[:-10] + "_audio.m4s"
        if path.exists(audio_path):
            output = filepath[:-10] + ".mp4"
            flag = merge_video(filepath, audio_path, output)
            if delete and flag:
                os.remove(filepath)
                os.remove(audio_path)


def auto_merge_all(directory):
    """自动合并指定文件夹下的所有视频和音频文件"""
    for i in os.listdir(directory):
        filepath = path.join(directory, i)
        if path.isfile(filepath):
            auto_merge(filepath)


if __name__ == "__main__":
    # 获取用户输入的文件夹路径，并自动合并其中的所有视频和音频文件
    directory = input("请输入文件所在文件夹: ")
    auto_merge_all(directory)
