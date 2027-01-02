'use strict';
const el = id => document.getElementById(id);
const paths = {
  lens:'M17 10a7.25 7.25 0 1 1-14.5 0 7.25 7.25 0 1 1 14.5 0 M15 15.4l6 6 M5.6 10h2l1.6-3.1 1.8 6.2 1.5-3.1h1.7',
  terminal:'M5 6l6 6-6 6 M12 18h7', play:'M6 4l14 8-14 8z', pause:'M8 5v14M16 5v14',
  stop:'M6 5h12q1 0 1 1v12q0 1-1 1H6q-1 0-1-1V6q0-1 1-1z',
  moon:'M21 14A9.4 9.4 0 0 1 10 3a9.2 9.2 0 1 0 11 11z',
  sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2V4M12 20v2M2 12H4M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5',
  server:'M4 3h16q1 0 1 1v5q0 1-1 1H4q-1 0-1-1V4q0-1 1-1ZM4 14h16q1 0 1 1v5q0 1-1 1H4q-1 0-1-1v-5q0-1 1-1ZM6.5 6.5h.1M6.5 17.5h.1M16 6.5h1.5M16 17.5h1.5',
  cut:'M8 12l-2 2q-2 2 0 4t4 0l2-2m4-4 2-2q2-2 0-4t-4 0l-2 2M3 3l18 18',
  shield:'M12 2 21 6v5q0 7-9 11-9-4-9-11V6zM8.5 12l2.5 2.5 5-5',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
  unlock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0m-4 8v2',
  book:'M5 3h14v18H5zM9 3v18M13 8h3m-3 4h3',
  timer:'M20 14a8 8 0 1 1-16 0 8 8 0 1 1 16 0M12 10v4l3 2M10 2h4m4 6 2-2',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
  filter:'M3 5h18l-7 8v6l-4 2v-8z', left:'M19 12H5m6-6-6 6 6 6',down:'M6 9l6 6 6-6',
  activity:'M2 12h5l3-9 4 18 3-9h5',history:'M3 4v6h6M3.4 10a9 9 0 1 1 .9 7M12 7v5l3 2',
  incident:'M16 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 7 7M5 10h2l1-3 2 6 1-3h2',
  config_compare:'M5 3v8m0 4v6M12 3v3m0 4v11m7-18v10m0 4v4M3 11h4v4H3zM10 6h4v4h-4zM17 13h4v4h-4z',
  containers:'M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5m-9 5v10M7 4.8l9.5 4.7',
  network:'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4m-6 4v-4h12v4',
  overview:'M3 4h18v13H3zM8 21h8m-4-4v4M6 11h3l2-4 2 7 2-3h3',
  file:'M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4',
  code:'M5 3h9l5 5v13H5zM14 3v6h5m-9 3-2 3 2 3m4-6 2 3-2 3',
  copy:'M8 8h12v13H8zM4 16V3h11', list:'M4 6h.1M8 6h12M4 12h.1M8 12h12M4 18h.1M8 18h12',
  ok:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7.6 12l3 3 6-6',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9v.2',
  alert:'M10.3 4a2 2 0 0 1 3.4 0L22 18.4A1.8 1.8 0 0 1 20.4 21H3.6A1.8 1.8 0 0 1 2 18.4zM12 10v4m0 3v.1',
  error:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9l6 6m0-6-6 6',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2'
};
function icon(key) {
  const ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg'), path=document.createElementNS(ns,'path');
  svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('class','ico');svg.setAttribute('aria-hidden','true');
  path.setAttribute('d',Object.hasOwn(paths,key)?paths[key]:paths.activity);
  if(key==='stop')path.setAttribute('fill','currentColor');
  svg.append(path);return svg;
}
document.querySelectorAll('[data-i]').forEach(node=>node.prepend(icon(node.dataset.i)));
function add(parent,tag,text,cls) {
  const node=document.createElement(tag);node.textContent=text??'';
  if(cls)node.className=cls;
  parent.append(node);return node;
}
function named(btn,key,text){btn.replaceChildren(icon(key),document.createTextNode(text))}
const names={health:'硬件健康',interfaces:'接口检查',traffic:'流量采样',optical:'光模块',vlan:'VLAN',stp:'生成树',aggregation:'链路聚合',overview:'系统概览',config_compare:'配置一致性',incident:'故障回溯',logs:'日志分析',containers:'容器状态',processes:'进程检查',services:'系统服务',network:'网络状态',storage:'磁盘与目录',changes:'变更追溯',performance:'性能采样',control:'人工管控'};
const labels={unsupported:'指令不支持或权限不足',unparsed:'未识别',empty:'空响应',switch_session_failed:'交换机会话失败，请核对厂商、权限、分页或提示符。',password_unavailable:'未提供本机 SSH 密码变量',
  ok:'已采集',running:'执行中',queued:'排队中',blocked:'已拦截',waiting:'待确认',partial:'部分完成',error:'错误',insufficient:'证据不足',not_configured:'未配置',
  locked:'已锁定',ready:'允许诊断',paused:'已暂停',denied:'已拒绝',approval_timeout:'确认超时',cancelled:'已取消',panel_required:'需要控制台',
  pause:'暂停',resume:'恢复',stop:'紧急停止',disconnect:'断开',unlock:'解锁',approve:'批准',deny:'拒绝',policy:'调整审批',directory_scan:'递归目录统计',
  confirmation:'等待人工批准',missing:'缺少组件',failed:'失败',timeout:'超时',truncated:'已截断',unreadable:'不可读',wrong_service:'实例不符',
  not_running:'未运行',changed_during_collection:'版本变动',busy:'队列已满',closed:'已关闭',auto:'自动放行',confirm:'逐批确认',
  check_connection_key_or_remote_python:'无法执行采集，请检查 SSH 连接、私钥和远端 Python 环境。',
  host_key_or_public_key_rejected:'主机密钥校验或登录认证失败。'
};
const probes={version:'系统信息',cpu:'处理器',ram:'内存',fans:'硬件环境',supply:'电源',thermal:'温度',ports:'端口列表',detail:'接口详情',repeat:'二次采样',dom:'光模块诊断',buffer:'设备日志',tree:'生成树',bundle:'聚合组',vlan_table:'VLAN 表',trunks:'端口模式',
  yaml_file:'应用配置',template_file:'安装模板',install_log:'安装日志',current_listeners:'监听端口',
  system:'系统版本',load:'系统负载',memory:'内存',uptime:'启动时间',space:'磁盘空间',inodes:'索引节点',blocks:'块设备',sizes:'目录占用',
  cpu_top:'CPU 占用',rss_top:'内存占用',process:'目标进程',failed:'失败服务',unit:'目标服务',interfaces:'网卡统计',addresses:'网卡地址',
  routes:'路由表',listeners:'监听端口',sockets:'套接字统计',log_file:'应用日志',container_log:'容器日志',journal:'系统日志',docker:'容器清单',
  instance:'容器实例',deployment:'部署版本',env_file:'配置文件',runtime_env:'容器环境',service_env:'服务定义',boots:'启动记录',
  logins:'登录记录',schedule:'计划任务',events:'变更事件',update_log:'更新日志',env_mtime:'文件修改时间',sample:'性能采样',pressure:'资源压力',history:'历史指标'
};
const probeIcons={yaml_file:'config_compare',template_file:'code',install_log:'file',current_listeners:'network',docker:'containers',system:'overview'};
const toolIcons={logs:'file',services:'server',storage:'server',changes:'history',control:'shield'};
const palette={config_compare:'violet',containers:'sapphire',network:'',overview:'slate',changes:'violet',services:'sapphire',logs:'sapphire'};
const pick=(map,key)=>Object.hasOwn(map,key)?map[key]:key;
const checkName=key=>/^history_[1-4]$/.test(key)?'历史日志 '+key.slice(-1):pick(probes,key);
const display=r=>s?.device!=='linux'&&r.tool==='overview'?'设备概览':pick(names,r.tool);
const label=k=>pick(labels,k);
const active=k=>['running','queued','waiting'].includes(k);
const tone=k=>k==='ok'?'good':['locked','blocked','error','failed','stop'].includes(k)?'bad':['queued','running','pause','resume','approve','unlock','policy','disconnect','cancelled'].includes(k)?'note':'warn';
const glyph=k=>({good:'ok',bad:'error',note:'clock',warn:'alert'})[tone(k)];
function stamp(val,day=false) {
  const d=new Date(val);
  if(Number.isNaN(d.valueOf()))return '—';
  const pad=n=>String(n).padStart(2,'0');
  const ymd=[d.getFullYear(),pad(d.getMonth()+1),pad(d.getDate())].join('-');
  return (day?ymd+' ':'')+[d.getHours(),d.getMinutes(),d.getSeconds()].map(pad).join(':');
}
const duration=n=>n==null||n===''?'—':n>=1000?(n/1000).toFixed(2)+' s':n+' ms';
const hasFinding=r=>!!(r.evidence?.findings?.length||r.changed?.length||r.evidence?.events?.some(e=>e.kind!=='config_loaded'));
const needsReview=r=>hasFinding(r)||['blocked','error','partial','insufficient','not_configured','waiting','stop','deny'].includes(r.status);
const normalState=r=>r.status==='ok'&&hasFinding(r)?'发现异常':label(r.status);
function badge(parent,r,compact=false){
  const finding=compact&&hasFinding(r)&&r.status==='ok';
  const t=add(parent,'span',compact?normalState(r):label(r.status),'chip '+(finding?'warn':tone(r.status)));
  t.prepend(icon(finding?'alert':glyph(r.status)));
}
const sidebar=location.pathname.startsWith('/replay');
let viewing=sidebar;
const scope='__SCOPE__';
// Retain the original browser pairing namespace across the rename.
const storageKey='linux-diag.resume.'+scope;
function stored(key,value,persist=false){
  try{
    const store=persist?localStorage:sessionStorage;
    if(value===undefined)return store.getItem(key);
    if(value)store.setItem(key,value);else store.removeItem(key);
    return store.getItem(key)===value;
  }catch{return null}
}
let token=sidebar?location.pathname.split('/')[2]:location.hash.slice(1)||stored('access');
let ticket=sidebar?stored(storageKey,undefined,true):null;
function cleanPath(){
  try{history.replaceState(null,'',sidebar?'/replay':'/')}catch{}
}
if(!sidebar&&token&&stored('access',token))cleanPath();
const auth={Authorization:'Bearer '+token};
function access(){
  el('viewerActions').hidden=!viewing;
  el('operatorActions').hidden=viewing;
  document.title=viewing?'OpsLens MCP · 诊断回放':'OpsLens MCP · 诊断控制台';
  document.querySelector('.subtitle').textContent=viewing?'诊断回放':'诊断控制台';
}
access();
el('manage').onclick=()=>{
  el('problem').textContent='请选择当前 MCP 生成的本机控制台 HTML 文件。仅在本页读取，不上传文件。';
  el('launcher').click();
};
el('launcher').onchange=async e=>{
  const file=e.target.files[0];
  e.target.value='';
  if(!file||!online)return;
  const active=s.instance;
  try{
    if(file.size>2048)throw Error();
    const src=await file.text();
    if(!src.startsWith('<!doctype html><!-- Linux Diagnostics session -->'))throw Error();
    const marker='href="'+location.origin+'/#';
    if(!src.includes(marker))throw Error();
    const operator=src.split(marker)[1].split('"')[0];
    if(!/^[a-zA-Z0-9_-]{43}$/.test(operator))throw Error();
    const candidate={Authorization:'Bearer '+operator};
    const check=await fetch('/operator',{headers:candidate});
    if(!check.ok||!online||s.instance!==active)throw Error();
    auth.Authorization=candidate.Authorization;
    viewing=false;
    el('problem').textContent='';
    access();render();
  }catch{el('problem').textContent='文件与当前会话不匹配，请重新选择本次生成的入口文件。'}
};
const narrow=matchMedia('(max-width:790px)');
let s=null,online=false,past=false,selected=null,frozen=null,review=false,terminal=false,timing=null,expanded=false;
function theme(dark) {
  document.documentElement.classList.toggle('dark',dark);
  const btn=el('theme');
  btn.replaceChildren(icon(dark?'sun':'moon'));
  btn.title=dark?'切换浅色模式':'切换深色模式';
  btn.setAttribute('aria-label',btn.title);
  stored('theme',dark?'dark':'light');
}
theme(stored('theme')==='dark');
el('theme').onclick=()=>theme(!document.documentElement.classList.contains('dark'));
function tick(){
  if(!timing||timing.finished||!s)return;
  const seconds=Math.floor((performance.now()-timing.start)/1000);
  el('watch').textContent=[Math.floor(seconds/60),seconds%60].map(n=>String(n).padStart(2,'0')).join(':');
  el('totals').textContent=(s.count-timing.count)+' 次请求，工具累计 '+(s.total_ms-timing.ms)+' ms';
}
el('timer').onclick=()=>{
  if(!s)return;
  if(!timing||timing.finished){
    timing={start:performance.now(),count:s.count,ms:s.total_ms};
    el('timing').hidden=false;named(el('timer'),'timer','结束计时');tick();
  }else{tick();timing.finished=true;named(el('timer'),'timer','重新计时')}
  el('timer').classList.toggle('live',!timing.finished);
};
setInterval(tick,250);

function message(parent,key,heading,tip) {
  const box=add(parent,'div','','empty');
  add(box,'span','','square').append(icon(key));
  add(box,'strong',heading);if(tip)add(box,'p',tip);
}
const eventNames={startup_failed:'启动失败',rollback_attempt:'尝试回退配置',config_loaded:'配置加载完成',yaml_type:'配置类型错误'};
const switchNames={ruijie:'锐捷 · RGOS',h3c:'华三 · Comware',huawei:'华为 · VRP',cisco:'思科 · IOS / IOS XE'};
const flags={crc_growing:'CRC 增长',rx_errors_growing:'输入错误增长',tx_errors_growing:'输出错误增长',rx_drops_growing:'接收丢包增长',tx_drops_growing:'发送丢包增长',flaps_growing:'接口状态变化',rx_low:'接收光功率偏低',rx_high:'接收光功率偏高',tx_low:'发送光功率偏低',tx_high:'发送光功率偏高',fans_fault:'硬件状态异常',thermal_fault:'温度告警',supply_fault:'电源告警',port_fault:'异常禁用端口'};
function switchReport(parent,r){
  const e=r.evidence;
  if(!e)return;
  const d=e.delta, o=e.optical, focus=e.ports.find(p=>p.selected);
  const h=add(parent,'div','','swReport');
  if(e.port)add(h,'b',e.port,'swTitle mono');
  const info=add(h,'div','','swMetrics');
  function metric(key,val,unit,alert=false){
    if(val==null)return;
    const a=add(info,'div','',alert?'risk':'');
    add(a,'span',key);add(a,'strong',val);if(unit)add(a,'small',unit);
  }
  metric('CPU',e.cpu?.usage_pct,'%');
  metric('内存',e.ram?.usage_pct,'%');
  metric('机箱温度',e.thermal?.temperature_c??e.fans?.temperature_c,'°C');
  if(e.version)add(h,'p',[e.version.model,e.version.version,e.version.uptime].filter(Boolean).join('  ·  '),'dim');
  if(e.detail&&!d.state)metric('累计 CRC',e.detail.crc,'次');
  if(d.state==='measured'){
    const inc=d.increments;
    metric('CRC 增量',inc.crc==null?null:'+'+inc.crc,d.seconds+' 秒',inc.crc>0);
    for(const [field,title] of [['rx_errors','输入错误'],['tx_errors','输出错误'],['rx_drops','输入丢包'],['tx_drops','输出丢包'],['broadcasts','广播包']]){
      if(r.tool==='traffic'&&inc[field]!=null)metric(title,'+'+inc[field],'次');
    }
    for(const k of ['rx','tx'])if(d[k+'_bps']!=null&&r.tool==='traffic'){
      metric(k==='rx'?'接收速率':'发送速率',+(d[k+'_bps']/1000000).toFixed(3),'Mb/s');
      metric(k==='rx'?'接收利用率':'发送利用率',d[k+'_pct'],'%');
    }
  }else if(d.state)add(h,'p',d.state==='reset_or_wrap'?'计数回退或清零，本轮增量无效。':'两次采样缺少可比计数。','swHint');
  for(const k of ['rx','tx'])metric(k==='rx'?'接收光功率':'发送光功率',o[k+'_dbm'],'dBm',['low','high'].includes(o[k+'_alarm']));
  if(r.tool==='optical'){
    metric('模块温度',o.temperature_c,'°C');metric('电压',o.voltage_v,'V');metric('偏置电流',o.bias_ma,'mA');
  }
  if(e.findings.length){
    const box=add(h,'div','','swHint');
    add(box,'b',e.findings.map(x=>pick(flags,x)).join(' · '));
    if(o.rx_low_dbm!=null&&o.rx_alarm==='low')add(box,'div','设备接收下限 '+o.rx_low_dbm+' dBm。先核实对端发光和链路衰耗，再判断故障部件。');
  }
  if(o.rx_alarm==='unknown')add(h,'p','接收侧阈值或读数不全，不能判定光功率正常。','small');
  if(r.status==='insufficient')add(h,'p',r.tool==='incident'?'缺少匹配的历史事件，当前采样无法证明过去的故障原因。':'未得到可解析的证据。','swHint');
  if(e.ports.length){
    const header=add(h,'div','','section');
    add(header,'h3','端口快照');
    add(header,'span',e.ports.filter(p=>p.state==='up').length+' / '+e.ports.length+' 已连接','small');
    const rack=add(h,'div','','rack');
    const note=add(h,'div','','portNote');
    let last;
    const states={up:'已连接',down:'未连接',disabled:'已禁用',fault:'异常禁用'};
    for(const p of e.ports){
      const risk=p.state==='fault'||(p.selected&&e.findings.some(f=>!f.endsWith('_fault')));
      const b=add(rack,'button',p.port.split('/').pop(),'jack '+(risk?'fault':p.state));
      const text=[p.port,states[p.state],p.speed,p.duplex,risk?'有异常证据':''].filter(Boolean).join(' · ');
      b.title=text;b.setAttribute('aria-label',text);
      b.onclick=()=>{
        if(last)last.setAttribute('aria-pressed','false');
        last=b;b.setAttribute('aria-pressed','true');note.textContent=text;
      };
      if(p===focus||(!last&&!focus))b.click();
    }
    add(h,'div','点击查看端口快照　·　绿色已连接　灰色断开或禁用　红色需复核','small');
  }
  for(const k of ['fans','supply','thermal']){
    const sensors=e[k]?.sensors;
    if(sensors?.length)add(h,'p',sensors.slice(0,8).map(v=>v.component+' '+v.status).join(' · '),'portNote');
  }
  for(const k of ['vlan_table','trunks','tree','bundle','detail']){
    if(!e[k])continue;
    const block=add(h,'details','','swData');
    block.open=k!=='detail';
    add(block,'summary',checkName(k)+' · 结构化摘要');
    add(block,'pre',JSON.stringify(e[k],null,2),'mono');
  }
  if(e.events.length){
    const map={down:'断开',up:'恢复连接',flap:'链路抖动',optic:'光模块事件',stp:'拓扑事件',crc:'CRC 事件',power:'供电事件',reboot:'重启事件'};
    const bar=add(h,'div','','section');add(bar,'h3','设备日志');add(bar,'span','按设备原序 · 时区待核','small');
    for(const e1 of e.events.slice(0,12)){
      const a=add(h,'div','','swEvent');add(a,'time',e1.device_time||'时间未知');add(a,'span',e1.port||'设备');add(a,'b',pick(map,e1.kind));
    }
  }
}
function caseReport(parent,r){
  if(!r.case)return;
  const box=add(parent,'div','','caseNote');
  if(r.case.error){add(box,'b','证据文件不可用，请核对路径、模式和大小。');return}
  add(box,'b',r.case.saved?'本机已保存本次链路摘要':'本轮没有可保存的链路计数');
  const prev=r.case.previous;
  if(prev){
    add(box,'div','上一设备 · '+prev.node+' · '+prev.device+' · '+stamp(prev.utc,true));
    for(const link of prev.links)add(box,'div',link.port+' · '+Object.entries(link).filter(([k])=>k!=='port').map(([k,v])=>k+' '+v).join(' / '),'mono');
    add(box,'div','设备对应关系未验证，请核对实际接线和时间。');
  }
}

function evidence(parent,r) {
  if(r.interval)add(parent,"p","本批包含两次计数读取，采样间隔 "+r.interval+" 秒。","small");
  if(s.device!=="linux"&&r.evidence){switchReport(parent,r);return}
  const ev=r.evidence, events=ev?.events||[];
  const hit=events.find(e=>e.kind==='yaml_type');
  let heading='',desc='';
  if(r.status==='insufficient'){
    heading='证据不足，暂时无法判断';
    desc=r.tool==='incident'?'未读取到可用的历史日志。请核对日志映射、文件大小及权限。':'可比较的配置来源不足，请检查应用映射和读取权限。';
  }else if(r.reason){
    heading=label(r.status);
    desc=r.tool==='control'&&/^\d+$/.test(r.reason)?'关联请求 #'+r.reason:label(r.reason);
  }else if(r.changed?.length){
    heading='发现 '+r.changed.length+' 个配置差异';
    desc=r.changed.join('、')+' 在已读取的来源中取值不同。请核对应用实际加载的配置。';
  }else if(hit){
    heading='检测到 '+ev.type_error_count+' 次配置类型错误';
    desc='历史日志指向配置第 '+hit.config_line+' 行，期望 '+hit.expected+' 类型，实际为 '+hit.actual+'。';
    if(ev.listening_now?.length)desc+='当前监听端口 '+ev.listening_now.join('、')+'。';
  }else if(events.length){
    heading='提取到 '+events.length+' 组历史事件';
    desc='事件按日志时间排列，修复执行者尚未确认。';
  }else if(r.status==='partial'){
    heading='部分检查未完整返回';desc='请先查看失败或截断的分项。缺失信息可能影响故障判断。';
  }else if(r.status==='not_configured'){
    heading='尚未配置检查来源';desc='请核对当前节点的应用配置。';
  }else if(ev&&r.status==='ok'){
    heading='没有匹配到已支持的历史事件';desc='请确认日志覆盖了故障时段。';
  }
  if(!heading)return;
  const box=add(parent,'section','','evidence');
  box.append(icon('alert'));
  const text=add(box,'div','','grow');
  add(text,'strong',heading);add(text,'p',desc);
  if(!events.length)return;
  const line=add(text,'div','','timeline');
  for(const event of events){
    const entry=add(line,'div','','event');
    const ts=event.first||'时间未知';
    add(entry,'time',ts+(event.last&&event.last!==event.first?' – '+event.last:''));
    add(entry,'b',pick(eventNames,event.kind)+(event.count>1?' × '+event.count:''));
    add(entry,'div',checkName(event.source)+' · 第 '+event.first_log_line+' 行'+(event.config_line?' · 配置第 '+event.config_line+' 行':''));
  }
  add(line,'span','时间沿用日志时区，修复执行者未确认。');
  const more=add(box,'button','','more');
  function toggle(){
    line.hidden=!expanded;
    more.setAttribute('aria-expanded',String(expanded));
    more.replaceChildren(document.createTextNode(expanded?'收起':'时间线'),icon('down'));
  }
  more.onclick=()=>{expanded=!expanded;toggle()};toggle();
}
function outcome(parent,p,r){
  const status=p?.state||(active(r.status)?r.status:r.status==='blocked'?'blocked':'error');
  const text=p?(status==='ok'?'成功':label(status)):r.status==='running'?'待返回':
      r.status==='blocked'?'已拦截':active(r.status)?'待执行':'无结果';
  const tag=add(parent,'span',text,'outcome '+tone(status));
  tag.prepend(icon(glyph(status)));
}
function checks(parent,r){
  const parts=r.probes||{};
  const entries=past?Object.keys(parts).map(k=>[k,k]):Object.entries(r.commands||{});
  if(!entries.length)return;
  const bar=add(parent,'div','','section');
  const info=add(bar,'div','','row');
  add(info,'h3',past?'历史分项':'检查明细');
  add(info,'span',Object.keys(parts).length+' / '+entries.length+' 项已返回','small');
  const view=add(bar,'div','','seg');
  view.hidden=past;
  const table=add(parent,'div','','table'+(past?' history':''));
  const header=add(table,'div','','check head');
  for(const t of ['检查项',past?'检查标识':'文件 / 命令','状态','耗时'])add(header,'span',t);
  const cmd=add(parent,'div','','cmd');
  for(const [key,command] of entries){
    const p=parts[key];
    const row=add(table,'div','','check');
    const name=add(row,'span',checkName(key),'row');
    name.prepend(icon(Object.hasOwn(probeIcons,key)?probeIcons[key]:key.startsWith('history_')?'history':'file'));
    add(row,'code',command.replace(/^读取 /,''));
    outcome(row,p,r);
    add(row,'span',duration(p?.ms),'mono');
    if(past)continue;
    const item=add(cmd,'div','','cmdrow');
    add(item,'span','›','prompt mono');
    add(item,'code',command);
    outcome(item,p,r);
  }
  const a=add(view,'button','列表'), b=add(view,'button','命令');
  a.prepend(icon('list'));b.prepend(icon('terminal'));
  function toggle(){
    table.hidden=terminal&&!past;cmd.hidden=!table.hidden;
    for(const btn of [a,b]){
      const chosen=btn===a?!terminal:terminal;
      btn.classList.toggle('sel',chosen);btn.setAttribute('aria-pressed',String(chosen));
    }
  }
  a.onclick=()=>{terminal=false;toggle()};b.onclick=()=>{terminal=true;toggle()};toggle();
}
function showDetail(r) {
  const detail=el('detail');
  detail.replaceChildren();
  const head=add(detail,'div','','detail-head');
  const body=add(head,'div','');
  const title=add(body,'div','','row');
  add(title,'h2',display(r));badge(title,r);
  const meta=add(body,'div','','meta row');
  add(meta,'span',r.tool,'mono');
  add(meta,'span','','divider');
  add(meta,'time',stamp(r.utc,past));
  if(r.elapsed_ms!==undefined){
    add(meta,'span','','divider');add(meta,'span',duration(r.elapsed_ms),'mono');
  }
  if(r.reused){
    add(meta,'span','','divider');add(meta,'span',s.device==='linux'?'复用采集进程':'复用 SSH 终端');
  }
  const copy=add(head,'button','','btn');
  copy.id='copy';copy.title='复制摘要，不含命令和地址';copy.setAttribute('aria-label',copy.title);
  function copyText(glyph,text){
    copy.replaceChildren(icon(glyph));add(copy,'span',text,'wide');
    copy.title=text;copy.setAttribute('aria-label',text);
  }
  copyText('copy','复制摘要');
  copy.onclick=async()=>{
    const lines=[(s.mode==='demo'?'[演示数据] ':'')+display(r)+' · '+stamp(r.utc,true),
        label(r.status)+' · '+duration(r.elapsed_ms)];
    if(r.evidence?.type_error_count)lines.push('配置类型错误 '+r.evidence.type_error_count+' 次');
    if(r.changed?.length)lines.push('检测到 '+r.changed.length+' 个配置差异');
    if(r.evidence?.findings?.length)lines.push(r.evidence.findings.map(x=>pick(flags,x)).join(' · '));
    for(const [key,p] of Object.entries(r.probes||{})){
      lines.push([checkName(key),label(p.state),duration(p.ms)].join(' · '));
    }
    try{await navigator.clipboard.writeText(lines.join('\n'));copyText('ok','已复制')}
    catch{copyText('error','复制失败')}
    setTimeout(()=>copyText('copy','复制摘要'),1700);
  };
  evidence(detail,r);caseReport(detail,r);checks(detail,r);
  const hint=past?'历史回放仅保留操作、状态和耗时，不保存命令参数或业务输出。':
      active(r.status)?'清单是计划执行的检查。结果会在本批采集结束后显示。':
      r.status==='blocked'?'请求已被拦截或取消，所列检查不一定已执行。':
      '采集状态仅表示检查是否完成，业务是否恢复还需核验。';
  add(detail,'div',hint,'hintline small').prepend(icon('info'));
}
function draw(){
  if(!s)return;
  for(const id of ['current','past']){
    const on=past===(id==='past');
    el(id).classList.toggle('sel',on);el(id).setAttribute('aria-pressed',String(on));
  }
  const list=el('list'),detail=el('detail');
  const wasFocused=list.contains(document.activeElement), scroll=list.scrollTop;
  list.replaceChildren();
  const text=el('filter').value.trim().toLowerCase();
  const all=(past?s.history:s.rows).map((r,i)=>({...r,idx:past?i:r.id}));
  const rows=all.filter(r=>(!review||needsReview(r))&&
    [r.tool,display(r),r.status,normalState(r),label(r.status),r.reason,label(r.reason),
     ...Object.values(r.commands||{}),...Object.keys(r.probes||{}).map(checkName),
     ...Object.values(r.probes||{}).map(p=>label(p.state))].join(' ').toLowerCase().includes(text));
  const focus=rows.find(r=>r.idx===selected)||rows[0];
  const count=all.filter(needsReview).length;
  el('summary').textContent=(text||review?'匹配 '+rows.length+' / ':'共 ')+all.length+' 条记录';
  el('flagged').textContent=count?count+' 条需关注':'';
  el('attention').setAttribute('aria-pressed',String(review));
  const approving=s.waiting!=null&&online&&s.state==='ready'&&!viewing;
  const onRequest=!past&&focus?.id===s.waiting&&(!narrow.matches||el('grid').classList.contains('viewing'));
  el('approvals').hidden=!approving||!onRequest;
  el('pending').hidden=!approving||onRequest;
  if(!focus){
    el('grid').classList.remove('viewing');
    detail.replaceChildren();
    const msg=text||review?['search','没有匹配的记录','请修改关键词或取消筛选。']:
      past?['history','暂无历史记录',s.audit?'重启 MCP 后可回放本次会话的检查。':'启动时加上 --audit 可保存检查状态和耗时。']:
      ['activity','等待诊断请求',s.mode==='demo'?'点击“运行示例”体验检查过程。':'在智能体中发起一次诊断，检查记录会显示在这里。'];
    message(list,...msg);
    message(detail,'list','检查详情',past?'历史记录不包含日志原文。':'新请求会自动显示检查明细。');
    return;
  }
  for(const r of rows){
    const b=add(list,'button','','item'+(focus===r?' active':''));
    b.setAttribute('aria-pressed',String(focus===r));
    b.onclick=()=>{
      selected=r.idx;expanded=false;
      el('grid').classList.add('viewing');
      draw();
      if(narrow.matches){window.scrollTo(0,0);el('mobileBack').focus({preventScroll:true})}
    };
    const square=add(b,'span','','square '+(Object.hasOwn(palette,r.tool)?palette[r.tool]:''));
    square.append(icon(pick(toolIcons,r.tool)));
    const info=add(b,'span','','grow'),top=add(info,'span','','item-name');
    add(top,'strong',display(r));badge(top,r,true);
    const bottom=add(info,'span','','small');
    add(bottom,'time',stamp(r.utc,past));add(bottom,'span',duration(r.elapsed_ms),'mono');
  }
  list.scrollTop=selected===null?0:scroll;
  if(wasFocused&&!narrow.matches)list.querySelector('.active')?.focus({preventScroll:true});
  showDetail(focus);
}
function render(){
  if(!s)return;
  tick();
  const locked=s.state==='locked',paused=s.state==='paused',demo=s.mode==='demo';
  const wait=s.rows.find(r=>r.id===s.waiting);
  el('node').textContent=s.node;el('target').textContent=(s.device==='linux'?'':pick(switchNames,s.device)+' · ')+s.target+(s.case_enabled?' · 本地关联已启用':'');
  el('state').textContent=online?label(s.state):'状态未知';
  el('state').className=locked?'halted':paused||!online?'caution':'';
  el('ssh').textContent=demo?'本地演示':!online?'连接未知':s.connected?'SSH 已连接':'SSH 未连接';
  el('count').textContent=s.count;
  el('historyCount').hidden=!s.history.length;
  el('historyCount').textContent=s.history.length;
  el('audit').textContent=s.audit?'已启用审计':'仅会话记录';
  named(el('pause'),paused?'play':'pause',paused?'恢复':'暂停');
  el('pause').disabled=el('cut').disabled=el('policy').disabled=viewing||!online||locked;
  el('stop').hidden=locked;el('stop').disabled=!online;
  el('unlock').hidden=!locked;el('unlock').disabled=!online;
  el('policy').value=s.confirm?'confirm':'auto';
  el('timer').disabled=false;
  el('example').hidden=!demo||viewing;el('example').disabled=!online||s.state!=='ready'||!!(wait||s.running);
  el('notice').hidden=online&&!locked&&!paused&&!wait;
  el('notice').classList.toggle('lock',locked||!online);
  el('headline').textContent=!online?'控制台连接中断':locked?'已紧急锁定':paused?'已暂停接收新请求':wait?'等待批准 · '+display(wait):'';
  el('hint').textContent=!online?'显示的是离线前的快照，所有管控操作已禁用。':
    locked?'已取消排队请求并中断本地连接。远端进程退出可能有延迟。':
    paused?'已在运行的检查可以完成。恢复后需重新发起被拦截的请求。':
    wait?(wait.reason==='directory_scan'?'目录统计会递归读取文件系统。':'请核对检查清单。')+' 60 秒未确认将拒绝。':'';
  if(viewing&&wait&&online)el('hint').textContent='请先点击“启用管控”并选择本机控制台入口文件。等待 60 秒后自动拒绝。';
  if(wait){
    if(selected!==wait.id||past)window.scrollTo(0,0);
    selected=wait.id;past=false;review=false;el('filter').value='';el('grid').classList.add('viewing');
    el('approve').onclick=()=>act('approve',wait.id);
    el('deny').onclick=()=>act('deny',wait.id);
  }
  if(s.warning)el('problem').textContent=s.warning==='lock_write_failed'?'跨会话锁定保存失败，请勿重启 MCP。':'审计写入异常，请检查日志目录。';
  draw();
}
async function act(action,value){
  if(!online||viewing)return;
  el('problem').textContent='';
  try{
    const resp=await fetch('/control',{method:'POST',headers:{...auth,'Content-Type':'application/json'},body:JSON.stringify({action,value})});
    if(!resp.ok)throw Error();
  }catch{el('problem').textContent='操作未确认，请核对连接和当前状态。'}
}
el('pause').onclick=()=>act(s.state==='paused'?'resume':'pause',s.generation);
el('cut').onclick=()=>act('disconnect');el('stop').onclick=()=>act('stop');
el('unlock').onclick=()=>{frozen=s.generation;el('verify').showModal()};
el('back').onclick=()=>el('verify').close();el('yes').onclick=()=>{el('verify').close();act('unlock',frozen)};
el('policy').onchange=e=>act('policy',e.target.value);
function chooseTab(isPast){
  past=isPast;selected=null;review=false;expanded=false;
  el('filter').value='';el('grid').classList.remove('viewing');draw();
}
el('example').onclick=()=>{chooseTab(false);act('example')};
for(const name of ['current','past'])el(name).onclick=()=>chooseTab(name==='past');
el('attention').onclick=()=>{review=!review;selected=null;expanded=false;draw()};
el('filter').oninput=()=>{selected=null;expanded=false;draw()};
el('pending').onclick=render;
narrow.addEventListener('change',draw);
el('mobileBack').onclick=()=>{
  el('grid').classList.remove('viewing');draw();
  el('list').querySelector('.active')?.focus({preventScroll:true});
};
document.addEventListener('keydown',e=>{
  if(el('verify').open||e.altKey||e.ctrlKey||e.metaKey||e.target.matches('input,select'))return;
  if(e.key==='/'){
    e.preventDefault();el('grid').classList.remove('viewing');draw();el('filter').focus();
  }
  if(e.key==='Escape'&&narrow.matches)el('mobileBack').click();
});
function connected(ok,message=''){
  online=ok;
  el('link').classList.toggle('off',!ok);
  const text=ok?'本机在线':'控制台离线';
  el('link').querySelector('span').textContent=text;el('link').title=text;
  el('manage').disabled=!ok;
  if(!ok||el('problem').dataset.network==='true')el('problem').textContent=message;
  el('problem').dataset.network=String(!ok);
  render();
}
const expired='回放未配对或已过期。请在当前客户端重新调用回放工具，打开它返回的新链接。';
async function pair(signal){
  // A re-opened sidebar can also pick up pairing from another tab on this profile.
  ticket=stored(storageKey,undefined,true)||ticket;
  const initial=token&&'Bearer '+token;
  const resume=ticket&&'Resume '+ticket;
  for(const credential of s?[resume,initial]:[initial,resume]){
    if(!credential)continue;
    const resp=await fetch('/replay/session',{headers:{Authorization:credential},signal,redirect:'error'});
    if(resp.status===403)continue;
    if(!resp.ok)throw Error();
    const fresh=await resp.json();
    if(fresh.scope!==scope)break;
    if(s&&fresh.instance!==s.instance){
      // Destroy the old DOM, selected row, timers and any locally elevated role.
      if(stored(storageKey,fresh.ticket,true)){location.replace('/replay');return false}
      location.replace('/replay/'+fresh.viewer);return false;
    }
    token=fresh.viewer;ticket=fresh.ticket;
    if(viewing)auth.Authorization='Bearer '+token;
    if(stored(storageKey,ticket,true))cleanPath();
    return true;
  }
  return false;
}
let delay=600,activeStream;
async function listen(){
  const controller=new AbortController();
  activeStream=controller;
  let watchdog;
  let renew;
  function arm(){
    clearTimeout(watchdog);
    watchdog=setTimeout(()=>controller.abort(),14000);
  }
  arm();
  let message='连接中断，正在自动重连。请确认本机 MCP 正在运行。';
  try{
    const signal=controller.signal;
    if(sidebar&&!(await pair(signal))){
      message=expired;
    }else if(!token){
      message='请重新打开本次生成的控制台入口文件。';
    }else{
      const resp=await fetch('/events',{headers:{Authorization:'Bearer '+token},signal,redirect:'error'});
      if(resp.status===403)message=sidebar?'正在重新验证回放会话。':'控制会话已过期，请重新打开本次生成的入口文件。';
      if(!resp.ok)throw Error();
      // Refresh pairing while the original process is still serving this tab.
      if(sidebar)renew=setTimeout(()=>controller.abort(),12*60*60*1000);
      const reader=resp.body.pipeThrough(new TextDecoderStream()).getReader();
      let buf='';
      while(true){
        const {value,done}=await reader.read();
        if(done)break;
        arm();
        buf+=value;
        let end;
        while((end=buf.indexOf('\n\n'))>=0){
          const frame=buf.slice(0,end);buf=buf.slice(end+2);
          if(frame.startsWith('data: ')){
            s=JSON.parse(frame.slice(6));delay=600;
            el('version').textContent='v'+s.version;
            connected(true);
          }
        }
      }
    }
  }catch{}finally{
    clearTimeout(renew);clearTimeout(watchdog);controller.abort();
  }
  connected(false,message);
  setTimeout(listen,delay);delay=Math.min(6000,delay*2);
}
window.addEventListener('pageshow',e=>{if(e.persisted)activeStream?.abort()});
listen();
