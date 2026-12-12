"""Run the real main-loop model fusion block with calibrated pose evidence."""
import ast
from pathlib import Path
from types import SimpleNamespace

path=Path(__file__).resolve().parent.parent/'station.py'
tree=ast.parse(path.read_text())
fusion=next(n for n in ast.walk(tree) if isinstance(n,ast.If)
            and ast.unparse(n.test).startswith('active and tolerant and phone.activity'))
block=compile(ast.Module(body=[fusion],type_ignores=[]),str(path),'exec')
for label in ['UP','DOWN']:
    context=dict(active=True,tolerant=True,t=10,
                 phone=SimpleNamespace(activity='looking_away',last=10,
                                       model_face=True,model_person=True),
                 label=label,reason=None)
    exec(block,context)
    assert context['label']==label,(label,context['label'],context['reason'])
print('Calibrated UP and DOWN survive conflicting trained behavior')
