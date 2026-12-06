"""Record schema-3 takes with operator readiness prompts; never trains a model."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from collect_data import participant, positive

ROOT=Path(__file__).resolve().parent
TASKS=[('computer','看屏幕，打字或使用鼠标'),
       ('reading_writing','自然低头读写；一段可使用 Apple Pencil，另一段用普通笔'),
       ('looking_away','保持坐在座位上，向左右看，勿离开画面'),
       ('phone','举起手机实际使用，让手机进入画面，同时尽量保留脸部'),
       ('absent','在倒计时结束前离开座位和画面，结束后再回来')]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--participant',type=participant,required=True)
    parser.add_argument('--duration',type=positive,default=45)
    parser.add_argument('--takes',type=int,choices=range(1,6),default=2)
    parser.add_argument('--source',default='0')
    args=parser.parse_args()
    try:
        for take in range(1,args.takes+1):
            for behavior,instruction in TASKS:
                print(f'\n第 {take}/{args.takes} 轮：{behavior} — {instruction}',flush=True)
                input('准备好后按 Enter（Ctrl-C 结束整轮）：')
                conditions=input('可选环境/动作备注（如 pencil、光线；直接 Enter 跳过）：')
                output=ROOT/'data/recordings_v3'
                before=set(output.glob('*.json'))
                result=subprocess.run([sys.executable,str(ROOT/'collect_data.py'),
                    '--participant',args.participant,'--behavior',behavior,
                    '--duration',str(args.duration),'--countdown','10','--source',args.source,
                    '--output',str(ROOT/'data/recordings_v3'),
                    '--notes',f'person feature protocol; take {take}; {conditions}'],cwd=ROOT)
                if result.returncode:
                    raise SystemExit('录制出错，停止整轮；已有文件保留。')
                created=set(output.glob('*.json'))-before
                sessions=[json.loads(path.read_text()) for path in created]
                matching=[m for m in sessions if m.get('participant_id')==args.participant and m.get('behavior')==behavior]
                if len(matching)!=1 or matching[0].get('status')!='completed':
                    raise SystemExit('本段未完整结束，停止整轮；已有文件保留，请重录本段。')
                print(f"本段完成：{matching[0]['rows']} 行；有效脸部特征 {matching[0]['valid_feature_rows']} 行。",flush=True)
        print('整轮流程结束；训练不会自动启动。',flush=True)
    except (KeyboardInterrupt,EOFError):
        print('\n整轮已停止；已有数据保留。')


if __name__=='__main__':
    main()
