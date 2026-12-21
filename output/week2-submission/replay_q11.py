from pathlib import Path
import json
import tkinter as tk
from iconevolver.clients.windows.app import AdvisorApp
from iconevolver.clients.windows.trademark_window import TrademarkDialog
path=Path('output/week2-trademark-evaluation/live-results.json')
record=next(r for r in json.loads(path.read_text(encoding='utf-8')) if r['id']=='Q11')
root=tk.Tk();app=AdvisorApp(root);dialog=TrademarkDialog(app)
dialog.question.delete(0,'end');dialog.question.insert(0,record['question'])
dialog.render_result(record['answer'],record['hits'])
dialog.status.set('Recorded live Google response (Q11) - replay for Week 2 demonstration.')
root.mainloop()
