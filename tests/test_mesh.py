import io, json, pathlib, subprocess, tempfile, unittest
from hashlib import sha256
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit
from agentmesh import Mesh
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.root=pathlib.Path(self.tmp.name); self.m=Mesh(self.root/'state'); self.ids=self.m.workflow(self.root,'Build a sample')
 def tearDown(self): self.m.db.close(); self.tmp.cleanup()
 def test_dependency(self):
  with self.assertRaises(ValueError): self.m.run(self.ids[1])
 def test_demo_chain(self):
  for i in self.ids[:3]:
   self.assertEqual(self.m.run(i),'review'); self.m.approve(i)
  self.assertIn('SIMULATION',self.m.prompt(self.m.get(self.ids[3])))
  f=self.root/'result'; f.write_text('manual docs'); self.m.submit(self.ids[3],f); self.m.approve(self.ids[3]); self.assertTrue(all(r['state']=='approved' for r in self.m.rows())); self.assertEqual(self.m.count('codex'),0)
 def test_live_disabled(self):
  self.m.config['enabled']={'codex':False,'agy':False}
  with self.assertRaises(ValueError): self.m.run(self.ids[0],True)
 def test_no_mixed_modes(self):
  self.m.run(self.ids[0]); self.m.approve(self.ids[0]);
  with self.assertRaises(ValueError): self.m.run(self.ids[1],True)
 def test_reassign(self):
  self.m.reassign(self.ids[3],'codex'); self.assertEqual(self.m.get(self.ids[3])['provider'],'codex')
 def test_quota_fallback(self):
  self.m.config['enabled']={'codex':True,'agy':True}; self.m.config['daily_calls']={'codex':0,'agy':1}
  with patch('agentmesh.shutil.which',return_value='/fake/cli'):
   self.assertEqual(self.m.choose(self.m.get(self.ids[0]),False),'agy')
   with self.assertRaises(ValueError): self.m.choose(self.m.get(self.ids[1]),False)
 def test_failure(self):
  self.m.config['enabled']['codex']=True
  with patch('agentmesh.shutil.which',return_value='/fake/cli'),patch.object(self.m,'execute',side_effect=ValueError('mock error')):
   self.assertEqual(self.m.run(self.ids[0],True),'failed'); self.assertEqual(self.m.count('codex'),1)
  self.m.retry(self.ids[0]); self.assertEqual(self.m.get(self.ids[0])['state'],'pending')
 def test_live_run_rejects_changed_or_dirty_source(self):
  repo=self.root/'repo'; repo.mkdir(); subprocess.run(['git','init','-q',str(repo)],check=True)
  source=repo/'x.txt'; source.write_text('original\n')
  subprocess.run(['git','-C',str(repo),'add','.'],check=True)
  subprocess.run(['git','-C',str(repo),'-c','user.email=test@example.com','-c','user.name=Test','commit','-qm','base'],check=True)
  task=self.m.workflow(repo,'change text')[0]
  self.assertTrue(self.m.get(task)['base'])
  source.write_text('dirty\n')
  with self.assertRaisesRegex(ValueError,'uncommitted changes'):
   self.m.execute(self.m.get(task),'codex','prompt')
  subprocess.run(['git','-C',str(repo),'add','.'],check=True)
  subprocess.run(['git','-C',str(repo),'-c','user.email=test@example.com','-c','user.name=Test','commit','-qm','next'],check=True)
  with self.assertRaisesRegex(ValueError,'HEAD changed'):
   self.m.execute(self.m.get(task),'codex','prompt')
 def test_dashboard_groups_tasks_and_escapes_results(self):
  result=('### 已完成的步驟\n\n**請確認結果**\n\n'
          '| 項目 | 狀態 |\n| :--- | ---: |\n| 測試 | 完成 |\n\n'
          '<script>alert(1)</script>\n\n'
          '```html\n<b>literal</b>\n```\n\n'
          '- 第一項\n- 第二項')
  self.m.update(self.ids[0],'review',result,'codex','demo')
  page=self.m.dashboard_page('form-token')
  self.assertEqual(page.count('class="ticket"'),1)
  self.assertIn('href="/new-ticket"',page)
  self.assertNotIn('name="action" value="new"',page)
  self.assertNotIn('name="action" value="reassign"',page)
  self.assertNotIn('name="action" value="approve"',page)
  self.assertIn('name="csrf" value="form-token"',page)
  self.assertNotIn('href="/tools"',page)
  self.assertNotIn('今日剩餘本機呼叫',page)
  self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',page)
  self.assertNotIn('<script>alert(1)</script>',page)
  self.assertIn('<h5>已完成的步驟</h5>',page)
  self.assertIn('<strong>請確認結果</strong>',page)
  self.assertIn('<th scope="col">項目</th>',page)
  self.assertIn('<tr><td>測試</td><td>完成</td></tr>',page)
  self.assertIn('<pre><code>&lt;b&gt;literal&lt;/b&gt;</code></pre>',page)
  self.assertIn('<ul><li>第一項</li><li>第二項</li></ul>',page)
  self.m.approve(self.ids[0])
  ticket=self.m.dashboard_page('form-token',ticket_id=self.ids[0],embedded=True)
  self.assertIn('<summary>查看這一步的結果</summary>',ticket)
  self.assertIn('<tr><td>測試</td><td>完成</td></tr>',ticket)
 def test_dashboard_prioritizes_review_and_shows_patch_and_recorded_checks(self):
  _, implementer, reviewer, _=self.ids
  self.m.update(self.ids[0],'approved','Plan ready','codex','live')
  self.m.update(implementer,'approved','Patch ready','codex','live')
  self.m.update(reviewer,'review','Please review calculation','agy','live')
  (self.m.home/(implementer+'.patch')).write_text('+<sample>\n')
  event={'type':'item.completed','item':{'type':'command_execution','command':'python -m unittest','exit_code':1}}
  (self.m.home/(implementer+'.log')).write_text(json.dumps(event)+'\nSTDERR:\n')
  closed=self.m.general_task('Completed ticket','codex')
  self.m.update(closed,'approved','Done','codex','live')
  self.m.change_ticket(closed,'complete_ticket')
  page=self.m.dashboard_page('token',view='attention')
  self.assertIn('③ 審查',page)
  self.assertIn('Please review calculation',page)
  self.assertIn(f'/patch?id={implementer}',page)
  self.assertIn('python -m unittest',page)
  self.assertIn('退出碼 1',page)
  self.assertNotIn('Completed ticket',page)
  self.assertIn('Completed ticket',self.m.dashboard_page('token',view='approved'))
 def test_project_view_lanes_and_attribute_escaping(self):
  self.m.general_task('Title "><script>alert(1)</script>', 'codex')
  page=self.m.dashboard_page('token')
  self.assertIn('data-lane="todo"',page)
  self.assertIn('data-title="Title &quot;&gt;&lt;script&gt;',page)
  self.m.update(self.ids[0],'approved','Plan','codex','demo')
  page=self.m.dashboard_page('token')
  self.assertIn('data-lane="progress"',page)
  self.assertIn('進行中',page)
  self.m.update(self.ids[1],'review','Patch','codex','demo')
  self.assertIn('data-lane="attention"',self.m.dashboard_page('token'))
  for task in self.ids: self.m.update(task,'approved','Done','codex','demo')
  self.assertNotIn('data-lane="done"',self.m.dashboard_page('token'))
  self.m.change_ticket(self.ids[0],'complete_ticket')
  self.assertIn('data-lane="done"',self.m.dashboard_page('token'))
 def test_ticket_delete_and_restore_preserve_workflow(self):
  root,step,*_=self.ids
  self.m.update(step,'running')
  with self.assertRaises(ValueError): self.m.change_ticket(root,'delete_ticket')
  self.m.update(step,'review','Review this')
  self.m.change_ticket(root,'complete_ticket')
  self.m.change_ticket(root,'delete_ticket')
  self.assertNotIn('Build a sample',self.m.dashboard_page('token'))
  self.assertIn('data-lane="trash"',self.m.dashboard_page('token',view='trash'))
  self.m.change_ticket(root,'restore_ticket')
  self.assertIn('data-lane="done"',self.m.dashboard_page('token'))
  self.m.change_ticket(root,'reopen_ticket')
  self.assertIn('data-lane="attention"',self.m.dashboard_page('token'))
  self.assertEqual(self.m.get(step)['result'],'Review this')
 def test_general_task_without_git(self):
  task=self.m.general_task('Summarize a meeting','agy')
  self.assertEqual(self.m.get(task)['repo'],'')
  self.assertEqual(self.m.run(task),'review')
  self.assertIn('SIMULATION ONLY',self.m.get(task)['result'])
  self.m.approve(task)
  self.assertEqual(self.m.get(task)['state'],'approved')
 def test_dashboard_only_records_tickets(self):
  task=self.m.general_task('Historical ticket','muse')
  self.m.update(task,'review','Prior response','muse','manual')
  path='/ticket?'+urlencode({'id':task})
  panel_path=path+'&panel=1'
  board=self.m.dashboard_page('token')
  self.assertIn(f'href="{path}">Historical ticket</a>',board)
  self.assertIn('id="ticket-drawer"',board)

  with patch('agentmesh.ThreadingHTTPServer') as server, patch('agentmesh.secrets.token_urlsafe',return_value='token'), patch('builtins.print'):
   self.m.dashboard(0)
  handler_class=server.call_args.args[1]

  def request(path, **fields):
   handler=handler_class.__new__(handler_class)
   handler.path=path
   output={}
   handler.send_response=lambda status: output.update(status=status)
   handler.send_error=lambda status,*args: output.update(status=status)
   handler.send_header=lambda key,value: output.update({key:value})
   handler.end_headers=lambda: None
   handler.wfile=io.BytesIO()
   if fields:
    data=urlencode({'csrf':'token','id':task,'return_ticket':task,'panel':'1',**fields}).encode()
    handler.rfile=io.BytesIO(data)
    handler.headers={'Content-Length':str(len(data))}
    handler.do_POST()
   else:
    handler.do_GET()
   return output,handler.wfile.getvalue().decode()

  response,page=request(panel_path)
  self.assertEqual(response['status'],200)
  self.assertIn('ticket-embedded',page)
  self.assertNotIn('class="topbar"',page)
  self.assertIn('Prior response',page)
  self.assertNotIn('Build a sample',page)
  self.assertIn('來源：Muse',page)
  self.assertNotIn('變更接續位置',page)
  self.assertIn('<label>AI 工具<select id="tool-filter">',board)
  tool_options=board.split('<select id="tool-filter">',1)[1].split('</select>',1)[0]
  self.assertEqual(tool_options,('<option value="">所有工具</option>'
                                 '<option value="codex">Codex</option>'
                                 '<option value="gemini">Gemini</option>'
                                 '<option value="muse">Muse</option>'))
  self.assertIn('data-tools="muse"',board)
  response,_=request('/action',action='tracking_status',state='tracking_waiting',notes='Waiting for an email')
  self.assertIn('panel=1',response['Location'])
  _,page=request(panel_path)
  self.assertIn('等待外部回覆',page)
  self.assertIn('Waiting for an email',page)
  self.assertEqual(self.m.get(task)['state'],'review')
  self.assertIn('Prior response',page)
  request('/action',action='complete_ticket')
  _,page=request(path)
  self.assertIn('已完成',page)
  self.assertNotIn('更新狀態與紀錄',page)
  request('/action',action='reopen_ticket')
  _,page=request(path)
  self.assertIn('等待外部回覆',page)
  self.assertIn('Waiting for an email',page)

  response,page=request('/new-ticket')
  self.assertEqual(response['status'],200)
  self.assertIn('name="title"',page)
  self.assertNotIn('name="provider"',page)
  response,page=request('/action',id='',return_ticket='',panel='',action='new',
                        title='',state='tracking_todo',notes='Keep this draft')
  self.assertEqual(response['status'],400)
  self.assertIn('Keep this draft</textarea>',page)
  response,_=request('/action',id='',return_ticket='',panel='',action='new',
                     title='A new ticket',project='Research',source='Muse、Ｇｅｍｉｎｉ',state='tracking_todo',notes='Initial note')
  self.assertEqual(response['status'],303)
  _,page=request(response['Location'])
  for text in ('A new ticket','Research','Muse、Ｇｅｍｉｎｉ','Initial note'):
   self.assertIn(text,page)
  self.assertIn('data-project="Research" data-tools="muse gemini"',self.m.dashboard_page('token'))
  for route in ('/tools','/handoff','/handoff-page'):
   self.assertEqual(request(route)[0]['status'],404)
  for action in ('run','followup','approve','reassign','connect','check_ui','submit','refresh_quota','computer_use','tracking_destination'):
   self.assertEqual(request('/action',action=action)[0]['status'],404)
  self.assertEqual(list(self.m.db.execute('SELECT * FROM runs')),[])
 def test_general_task_does_not_switch_provider(self):
  task=self.m.general_task('Prepare a summary','codex')
  self.m.config['daily_calls']={'codex':0,'agy':5}
  with patch('agentmesh.shutil.which',return_value='/fake/cli'):
   with self.assertRaisesRegex(ValueError,'No enabled provider'):
    self.m.choose(self.m.get(task),False)
 def test_general_live_uses_read_only_workspace(self):
  task=self.m.general_task('Write a short outline')
  def fake(cmd,*args,**kwargs):
   self.assertIn('--skip-git-repo-check',cmd)
   self.assertIn('read-only',cmd)
   self.assertFalse((kwargs['cwd']/'.git').exists())
   events=[{'type':'item.completed','item':{'type':'agent_message','text':'Outline ready'}},{'type':'turn.completed'}]
   return subprocess.CompletedProcess(cmd,0,'\n'.join(json.dumps(event) for event in events),'')
  with patch('agentmesh.shutil.which',return_value='/fake/cli'),patch('agentmesh.subprocess.run',side_effect=fake):
   self.assertEqual(self.m.run(task,True),'review')
  self.assertIn('Outline ready',self.m.get(task)['result'])
 def test_general_antigravity_uses_plan_mode(self):
  task=self.m.general_task('Summarize a topic','agy')
  def fake(cmd,*args,**kwargs):
   self.assertEqual(cmd[0],'agy')
   self.assertIn('--mode',cmd)
   self.assertIn('plan',cmd)
   self.assertFalse((kwargs['cwd']/'.git').exists())
   return subprocess.CompletedProcess(cmd,0,json.dumps({'status':'SUCCESS','response':'Summary ready'}),'')
  with patch('agentmesh.shutil.which',return_value='/fake/cli'),patch('agentmesh.subprocess.run',side_effect=fake):
   self.assertEqual(self.m.run(task,True),'review')
  self.assertIn('Summary ready',self.m.get(task)['result'])
 def test_browser_general_task_records_reply(self):
  for provider in ('muse_ui','gemini_ui','dot_ui'):
   with self.subTest(provider=provider):
    task=self.m.general_task('Draft a note',provider)
    prompt=self.m.prompt(self.m.get(task),provider)
    digest=sha256(prompt.encode()).hexdigest()
    def fake(cmd,*args,**kwargs):
     self.assertEqual(cmd[0],'node')
     self.assertEqual(cmd[3],provider)
     self.assertEqual(json.loads(kwargs['input'])['prompt'],prompt)
     return subprocess.CompletedProcess(cmd,0,json.dumps({'status':'ok','response':'Draft ready'}),'')
    with patch('agentmesh.subprocess.run',side_effect=fake) as worker:
     with self.assertRaisesRegex(ValueError,'重新確認'):
      self.m.run(task,True)
     with self.assertRaisesRegex(ValueError,'重新確認'):
      self.m.run(task,True,expected_provider=provider,confirmed_prompt_hash='stale')
     worker.assert_not_called()
     self.assertEqual(self.m.get(task)['state'],'pending')
     self.assertEqual(self.m.run(task,True,expected_provider=provider,confirmed_prompt_hash=digest),'review')
    self.assertIn('Draft ready',self.m.get(task)['result'])
    self.assertEqual(self.m.get(task)['actual'],provider)
 def test_browser_login_and_uncertain_states(self):
  task=self.m.general_task('Plan a trip','gemini_ui')
  confirmation={'expected_provider':'gemini_ui','confirmed_prompt_hash':sha256(self.m.prompt(self.m.get(task),'gemini_ui').encode()).hexdigest()}
  replies=[{'status':'login_required'},{'status':'uncertain'}]
  def fake(cmd,*args,**kwargs):
   return subprocess.CompletedProcess(cmd,0,json.dumps(replies.pop(0)),'')
  with patch('agentmesh.subprocess.run',side_effect=fake):
   self.assertEqual(self.m.run(task,True,**confirmation),'waiting_login')
   self.m.retry(task)
   self.assertEqual(self.m.run(task,True,**confirmation),'needs_reconciliation')
  with self.assertRaises(ValueError): self.m.retry(task)
 def test_dot_is_available_for_general_tasks(self):
  task=self.m.general_task('Summarize these notes','dot_ui')
  self.assertEqual(self.m.get(task)['provider'],'dot_ui')
  page=self.m.dashboard_page('token')
  self.assertIn('Dot 介面',page)
  self.assertNotIn('檢查 Dot 介面 連線',page)
  manual=self.m.general_task('Draft an outline','dot')
  self.assertEqual(self.m.get(manual)['provider'],'dot')
  self.assertIn('Do not use connected apps',self.m.prompt(self.m.get(manual)))
  self.m.mark_handoff_sent(manual,'dot')
  self.assertEqual(self.m.get(manual)['state'],'waiting_reply')
  self.assertIn('等待外部回覆',self.m.dashboard_page('token'))
  with self.assertRaises(ValueError): self.m.mark_handoff_sent(manual,'dot')
  response=self.root/'dot-response.txt'; response.write_text('AGENTMESH_DOT_READY')
  self.m.submit(manual,response)
  self.assertEqual(self.m.get(manual)['state'],'review')
 def test_auto_general_selects_available_cli(self):
  task=self.m.general_task('Summarize this problem','auto')
  self.m.config['enabled']={'codex':False,'agy':True}
  with patch('agentmesh.shutil.which',return_value='/fake/cli'):
   self.assertEqual(self.m.choose(self.m.get(task),False),'agy')
 def test_auto_routes_to_ready_browser(self):
  task=self.m.general_task('幫我寫作一段活動文案','auto')
  self.m.set_ui_ready('muse_ui',True)
  with patch('agentmesh.shutil.which',return_value='/fake/cli'):
   self.assertEqual(self.m.choose(self.m.get(task),False),'muse_ui')
  self.m.set_ui_ready('muse_ui',False)
  with patch('agentmesh.shutil.which',return_value='/fake/cli'):
   self.assertEqual(self.m.choose(self.m.get(task),False),'codex')
 def test_expected_provider_prevents_changed_route(self):
  task=self.m.general_task('請寫作一段短文','auto')
  self.m.set_ui_ready('muse_ui',True)
  with self.assertRaisesRegex(ValueError,'Selected provider changed'):
   self.m.run(task,True,expected_provider='codex')
  self.assertEqual(self.m.get(task)['state'],'pending')
 def test_auto_uses_ready_browser_when_cli_caps_are_empty(self):
  task=self.m.general_task('Summarize this issue','auto')
  self.m.config['daily_calls']={'codex':0,'agy':0}
  self.m.set_ui_ready('gemini_ui',True)
  self.assertEqual(self.m.choose(self.m.get(task),False),'gemini_ui')
 def test_second_opinion_uses_another_cli(self):
  first=self.m.general_task('Explain this issue','auto')
  self.m.update(first,'approved','First answer','codex','live')
  second=self.m.second_opinion(first)
  self.assertEqual(self.m.get(second)['dependency'],first)
  self.assertIn('First answer',self.m.prompt(self.m.get(second)))
  with patch('agentmesh.shutil.which',return_value='/fake/cli'):
   self.assertEqual(self.m.choose(self.m.get(second),False),'agy')
  with self.assertRaises(ValueError): self.m.second_opinion(first)
  self.m.update(second,'review','The first answer missed a limitation','agy','live')
  self.m.approve(second)
  synthesis=self.m.rows()[-1]
  self.assertEqual(synthesis['dependency'],second)
  self.assertEqual(synthesis['state'],'pending')
  self.assertIn('First answer',self.m.prompt(self.m.get(synthesis['id'])))
  self.assertIn('The first answer missed a limitation',self.m.prompt(self.m.get(synthesis['id'])))
  self.assertIn('整合答案',self.m.dashboard_page('token'))
 def test_central_answer_check_and_synthesis_flow(self):
  first=self.m.general_task('Explain a simple issue')
  self.m.config['enabled']={'codex':True,'agy':True}
  self.m.config['daily_calls']={'codex':5,'agy':5}
  replies=iter(['Primary answer','Independent correction','Integrated answer'])
  with patch('agentmesh.shutil.which',return_value='/fake/cli'),patch.object(self.m,'execute',side_effect=lambda *args: next(replies)):
   self.assertEqual(self.m.run(first,True),'review')
   self.m.approve(first)
   second=self.m.second_opinion(first)
   self.assertEqual(self.m.run(second,True),'review')
   self.m.approve(second)
   final=self.m.rows()[-1]['id']
   self.assertIn('Primary answer',self.m.prompt(self.m.get(final)))
   self.assertIn('Independent correction',self.m.prompt(self.m.get(final)))
   self.assertEqual(self.m.run(final,True),'review')
   self.m.approve(final)
  self.assertEqual([self.m.get(i)['actual'] for i in (first,second,final)],['codex','agy','codex'])
  self.assertEqual(self.m.get(final)['result'],'Integrated answer')
 def test_patch_roundtrip(self):
  repo=self.root/'repo'; repo.mkdir(); subprocess.run(['git','init','-q',str(repo)],check=True); (repo/'x.txt').write_text('old\n'); subprocess.run(['git','-C',str(repo),'add','.'],check=True); subprocess.run(['git','-C',str(repo),'-c','user.email=test@example.com','-c','user.name=Test','commit','-qm','base'],check=True)
  a,b,c,d=self.m.workflow(repo,'change text'); real=subprocess.run
  def fake(cmd,*args,**kwargs):
   if cmd[0]=='codex':
    (kwargs['cwd']/'x.txt').write_text('new\n'); return subprocess.CompletedProcess(cmd,0,json.dumps({'type':'item.completed','item':{'type':'agent_message','text':'implemented'}})+'\n'+json.dumps({'type':'turn.completed'}),'')
   if cmd[0]=='agy':
    self.assertEqual((kwargs['cwd']/'x.txt').read_text(),'new\n'); return subprocess.CompletedProcess(cmd,0,json.dumps({'status':'SUCCESS','response':'reviewed'}),'')
   return real(cmd,*args,**kwargs)
  self.m.update(a,'approved','plan','codex','live')
  with patch('agentmesh.subprocess.run',side_effect=fake),patch('agentmesh.shutil.which',return_value='/fake/cli'):
   self.m.config['enabled']={'codex':True,'agy':True}; self.assertEqual(self.m.run(b,True),'review',self.m.get(b)['result']); self.m.approve(b); self.assertEqual(self.m.run(c,True),'review',self.m.get(c)['result'])
  self.assertEqual((repo/'x.txt').read_text(),'old\n')
 def test_revision_produces_cumulative_patch(self):
  repo=self.root/'repo'; repo.mkdir(); subprocess.run(['git','init','-q',str(repo)],check=True)
  (repo/'x.txt').write_text('old\n'); subprocess.run(['git','-C',str(repo),'add','.'],check=True)
  subprocess.run(['git','-C',str(repo),'-c','user.email=test@example.com','-c','user.name=Test','commit','-qm','base'],check=True)
  a,b,c,d=self.m.workflow(repo,'change text'); self.m.update(a,'approved','plan','codex','live')
  real=subprocess.run
  def fake(cmd,*args,**kwargs):
   if cmd[0]=='codex':
    current=(kwargs['cwd']/'x.txt').read_text()
    (kwargs['cwd']/'x.txt').write_text('first\n' if current=='old\n' else 'fixed\n')
    return subprocess.CompletedProcess(cmd,0,json.dumps({'type':'item.completed','item':{'type':'agent_message','text':'done'}})+'\n'+json.dumps({'type':'turn.completed'}),'')
   if cmd[0]=='agy': return subprocess.CompletedProcess(cmd,0,json.dumps({'status':'SUCCESS','response':'reviewed'}),'')
   return real(cmd,*args,**kwargs)
  with patch('agentmesh.subprocess.run',side_effect=fake),patch('agentmesh.shutil.which',return_value='/fake/cli'):
   self.m.config['enabled']={'codex':True,'agy':True}
   self.assertEqual(self.m.run(b,True),'review'); self.m.approve(b)
   self.assertEqual(self.m.run(c,True),'review'); self.m.approve(c)
   fix,check=self.m.revision(c)
   self.assertEqual(self.m.run(fix,True),'review'); self.m.approve(fix)
   self.assertEqual(self.m.run(check,True),'review')
  target=self.root/'applied'; subprocess.run(['git','clone','-q',str(repo),str(target)],check=True)
  subprocess.run(['git','-C',str(target),'apply',str(self.m.home/(fix+'.patch'))],check=True)
  self.assertEqual((target/'x.txt').read_text(),'fixed\n')
if __name__=='__main__': unittest.main()
