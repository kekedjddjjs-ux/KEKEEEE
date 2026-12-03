const paths={home:'m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z',folder:'M3 7V5a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z',plus:'M12 5v14M5 12h14',minus:'M5 12h14',grid:'M3 3h7v7H3ZM14 3h7v7h-7ZM3 14h7v7H3ZM14 14h7v7h-7Z',shapes:'m12 3 5 8H7ZM3 15h7v7H3ZM21 18.5a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0',clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3 2',sparkles:'m12 3 2.3 6.7L21 12l-6.7 2.3L12 21l-2.3-6.7L3 12l6.7-2.3ZM20 2v4M18 4h4',settings:'m10 3-1 3-3 1-3 2 1 4-1 3 3 2 2 3 4-1 3 1 3-3 2-2-1-4 1-3-3-2-2-3ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',sun:'M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5',moon:'M20.5 13A9 9 0 0 1 11 3a9 9 0 1 0 9.5 10Z',help:'M9.5 8a2.5 2.5 0 1 1 4 2c-1 .6-1.5 1-1.5 3M12 17h.01',copies:'M8 3h11a2 2 0 0 1 2 2v12M5 7h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Z','file-edit':'M14 2H5a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-6M14 2v6h6M9 15l8-8 3 3-8 8-4 1Z',file:'M14 2H5a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V8ZM14 2v6h7',download:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4','arrow-up':'M12 19V5m-5 5 5-5 5 5','arrow-up-right':'M6 18 18 6M6 6h12v12','arrow-right':'M4 12h16m-6-6 6 6-6 6','arrow-left':'M20 12H4m6-6-6 6 6 6','chevron-down':'m7 10 5 5 5-5',shield:'m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6ZM8 12l3 3 5-6',pin:'M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0',search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',terminal:'m4 5 6 6-6 6M13 18h7',check:'m5 12 4 4L19 6',trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7',x:'m6 6 12 12M6 18 18 6',upload:'M12 16V3m-5 5 5-5 5 5M4 17v4h16v-4',paw:'M8.3 12.8c-1.6 2-4.9 4.1-3.3 6.4 1.6 2.3 4.1.4 7 .4s5.4 1.9 7-.4c1.6-2.3-1.7-4.4-3.3-6.4-2-2.4-5.4-2.4-7.4 0ZM7 7a2 3 0 1 1-4 0 2 3 0 0 1 4 0M12 4a2 3 0 1 1-4 0 2 3 0 0 1 4 0M17 4a2 3 0 1 1-4 0 2 3 0 0 1 4 0M22 7a2 3 0 1 1-4 0 2 3 0 0 1 4 0'};
const $=id=>document.getElementById(id);
const icon=name=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name]||paths.file}"/></svg>`;
function icons(root=document){root.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));}
icons();
const escapeHtml=str=>String(str??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let docs=[],active=null,attached=null,currentView='home',pendingPrompt='',uploadTarget='home',saveTimer,toastTimer,saveQueue=Promise.resolve(),saveError=null,revision=0;
function toast(message,error=false){$('toast').textContent=message;$('toast').classList.toggle('error',error);$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,error?12000:4500);}
async function api(url,options={}){let response;try{response=await fetch(url,options);}catch{throw Error('No se pudo conectar con Copito. Abrí Copito IA, dejá su ventana abierta y volvé a intentar.');}if(!response.ok){let message='Ocurrió un error. Intentá otra vez.';try{message=(await response.json()).detail;}catch{}throw Error(typeof message==='string'?message:'Revisá los datos e intentá otra vez.');}return response.status===204?null:response.json();}
const run=fn=>(...args)=>{try{Promise.resolve(fn(...args)).catch(err=>toast(err.message,true));}catch(err){toast(err.message,true);}};
function bind(id,event,fn){$(id).addEventListener(event,run(fn));}
function showView(name){if(currentView==='home'&&name!=='home')pauseWelcomeMusic();document.querySelectorAll('.view').forEach(el=>el.hidden=el.id!==`${name}-view`);currentView=name;document.querySelectorAll('[data-view]').forEach(el=>el.classList.toggle('active',el.dataset.view===name));$('breadcrumb-label').textContent=({home:'Tu estudio creativo',documents:'Mis documentos',tools:'Herramientas',editor:'Mi estudio · Editor A4'})[name];$('download-menu').hidden=true;window.scrollTo({top:0,behavior:'instant'});}
function dateLabel(date){return new Date(date).toLocaleDateString('es-AR',{day:'numeric',month:'short'});}
function fileCard(doc){return `<button class="file-card" data-open="${doc.id}">${doc.preview_url?`<img class="file-thumb" src="${doc.preview_url}" alt="">`:`<span class="file-thumb">${icon('file-edit')}</span>`}<span class="file-details"><strong>${escapeHtml(doc.name)}</strong><p>${doc.copies} ${doc.copies===1?'copia':'copias'} · A4 <span>· ${dateLabel(doc.created)}</span></p></span><span class="file-chevron">${icon('arrow-up-right')}</span></button>`;}
function emptyState(filtered=false){return `<button class="empty-state" data-upload><span class="empty-icon">${icon(filtered?'search':'folder')}</span><span><strong>${filtered?'No encontramos ese documento':'Tu próxima idea empieza con un archivo'}</strong><p>${filtered?'Probá con otro nombre.':'Adjuntá una imagen o creá tu primer documento.'}</p></span><span class="empty-arrow">${icon('plus')}</span></button>`;}
function renderFiles(){const term=$('document-search').value.toLowerCase();const filtered=docs.filter(d=>d.name.toLowerCase().includes(term));$('recent-files').innerHTML=docs.length?docs.slice(0,3).map(fileCard).join(''):emptyState();$('library-files').innerHTML=filtered.length?filtered.map(fileCard).join(''):emptyState(!!term);$('document-count').textContent=docs.length;$('recent-count').textContent=docs.length;$('sidebar-recents').innerHTML=docs.length?docs.slice(0,5).map(d=>`<button class="history-item" data-open="${d.id}">${icon('file')}<span>${escapeHtml(d.name)}</span></button>`).join(''):'<p class="sidebar-empty">Tus ideas empiezan acá.</p>';}
async function refreshDocs(){docs=await api('/api/documents');renderFiles();}
function updateLocal(doc){const index=docs.findIndex(d=>d.id===doc.id);if(index<0)docs.unshift(doc);else docs[index]=doc;renderFiles();}
function pickFile(target='home',prompt=''){uploadTarget=target;pendingPrompt=prompt;$('file-input').value='';$('file-input').click();}
function renderAttachment(){const chip=$('attachment-chip');chip.hidden=!attached;if(attached){chip.innerHTML=`${attached.preview_url?`<img src="${attached.preview_url}" alt="">`:icon('file')}<span>${escapeHtml(attached.name)}</span><button type="button" id="remove-attachment" aria-label="Quitar archivo adjunto">${icon('x')}</button>`;$('remove-attachment').onclick=()=>{attached=null;renderAttachment();};}}
async function upload(file){if(!file)return;toast('Copito está preparando tu archivo…');const form=new FormData();form.append('file',file);const doc=await api('/api/documents',{method:'POST',body:form});updateLocal(doc);if(uploadTarget==='editor'||pendingPrompt){await openEditor(doc);if(pendingPrompt){const prompt=pendingPrompt;pendingPrompt='';await applyPrompt(prompt);}}else{attached=doc;showView('home');renderAttachment();$('prompt-input').focus();}toast(doc.kind==='pdf'?'PDF listo. Se usará la primera página.':'¡Archivo listo! ¿Qué hacemos con él?');}
async function openEditor(doc){await flushSave();active=typeof doc==='string'?docs.find(d=>d.id===doc):doc;if(!active)throw Error('No encontramos el documento.');revision++;$('editor-name').value=active.name;$('copies-input').value=active.copies;$('margin-input').value=active.margin;$('orientation-input').value=active.orientation;$('body-input').value=active.body;$('restore-button').hidden=!(active.uppercase_enabled||active.cropped);$('body-label').textContent=active.kind==='document'?'Texto del documento':'Texto debajo de la imagen';$('editor-reply').textContent=active.kind==='pdf'?'Se copia la primera página del PDF.':active.kind==='document'?'Editá el texto en el panel o directamente en la hoja. El formato del Word original se convierte a texto editable.':'';$('save-state').innerHTML='<i></i> Guardado';showView('editor');renderPaper();}
function layout(copies,aspect,width,height,margin){const w=width-2*margin,h=height-2*margin;let best=null;for(let cols=1;cols<=copies;cols++){const rows=Math.ceil(copies/cols),last=copies-(rows-1)*cols,ch=h/rows,score=((copies-last)*Math.abs(Math.log((w/cols/ch)/aspect))+last*Math.abs(Math.log((w/last/ch)/aspect)))/copies;if(!best||score<best.score||(score===best.score&&(rows<best.rows||(rows===best.rows&&cols<best.cols))))best={score,rows,cols,last};}const boxes=[],ch=h/best.rows;for(let row=0;row<best.rows;row++){const count=row===best.rows-1?best.last:best.cols,cw=w/count;for(let col=0;col<count;col++)boxes.push([margin+col*cw,margin+row*ch,cw,ch]);}return boxes;}
function renderPaper(){if(!active)return;const horizontal=active.orientation==='horizontal',width=horizontal?297:210,height=horizontal?210:297,boxes=layout(active.copies,active.width/active.height,width,height,active.margin);const paper=$('a4-paper');paper.style.aspectRatio=`${width}/${height}`;paper.innerHTML=boxes.map(([x,y,w,h],i)=>`<div class="paper-cell" style="left:${x/width*100}%;top:${y/height*100}%;width:${w/width*100}%;height:${h/height*100}%">${active.preview_url?`<img src="${active.preview_url}" alt="Copia ${i+1}">`:''}${active.body||!active.preview_url?`<div class="paper-text" ${!active.preview_url?`contenteditable="true" role="textbox" aria-label="Texto, copia ${i+1}"`:''}>${escapeHtml(active.body)}</div>`:''}</div>`).join('');$('paper-detail').textContent=`${active.copies} ${active.copies===1?'copia':'copias'} · ${horizontal?'Horizontal':'Vertical'} · ${active.margin} mm`;$('orientation-input').value=active.orientation;$('paper-orientation').textContent=`A4 · ${horizontal?'Horizontal':'Vertical'}`;$('paper-size').textContent=`${width} × ${height} mm`;document.querySelectorAll('[data-copies]').forEach(b=>b.classList.toggle('selected',+b.dataset.copies===active.copies));}

function scheduleSave(){clearTimeout(saveTimer);$('save-state').textContent='Guardando…';revision++;saveTimer=setTimeout(()=>{saveTimer=null;run(persist)();},450);}
async function persist(){clearTimeout(saveTimer);saveTimer=null;if(!active)return;const snapshot={...active},version=revision;const request=()=>api(`/api/documents/${snapshot.id}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({copies:snapshot.copies,margin:snapshot.margin,body:snapshot.body,name:snapshot.name,orientation:snapshot.orientation})});saveQueue=saveQueue.catch(()=>{}).then(request).then(doc=>{saveError=null;if(active?.id===doc.id&&revision===version)$('save-state').innerHTML='<i></i> Guardado';updateLocal(doc);}).catch(err=>{saveError=err;$('save-state').textContent='No se pudo guardar';toast(err.message,true);});await saveQueue;}
async function flushSave(){if(saveTimer){clearTimeout(saveTimer);saveTimer=null;await persist();}await saveQueue;if(saveError)throw saveError;}
function setCopies(value){if(!active)return;const n=Math.trunc(Number(value));if(!Number.isFinite(n)||n<1||n>200){$('copies-input').value=active.copies;toast('Elegí entre 1 y 200 copias por hoja.',true);return;}active.copies=n;$('copies-input').value=n;renderPaper();scheduleSave();}
async function applyPrompt(message){await flushSave();const result=await api(`/api/documents/${active.id}/prompt`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message})});active=result.document;updateLocal(active);$('copies-input').value=active.copies;$('body-input').value=active.body;renderPaper();$('editor-reply').textContent=result.message;if(result.action==='uppercase'){if(!active.preview_url)throw Error('Adjuntá una imagen o un PDF para usarlo como referencia.');imageDialog(active);}}
async function blank(){await flushSave();const doc=await api('/api/documents/blank',{method:'POST'});updateLocal(doc);await openEditor(doc);$('body-input').focus();$('body-input').select();}
async function newProject(){await flushSave();attached=null;active=null;pendingPrompt='';renderAttachment();$('prompt-input').value='';showView('home');$('prompt-input').focus();}
document.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',run(async()=>{await flushSave();showView(b.dataset.view);})));document.addEventListener('click',run(async e=>{const card=e.target.closest('[data-open]');if(card)await openEditor(card.dataset.open);if(e.target.closest('[data-upload]'))pickFile('editor');const preset=e.target.closest('[data-copies]');if(preset)setCopies(+preset.dataset.copies);const exp=e.target.closest('[data-export]');if(exp){$('download-menu').hidden=true;await flushSave();if(window.CopitoAndroid){window.CopitoAndroid.export(active.id,exp.dataset.export);return;}toast('Preparando tu descarga…');const response=await fetch(`/api/documents/${active.id}/export/${exp.dataset.export}`);if(!response.ok){const data=await response.json();throw Error(data.detail||'No se pudo descargar.');}const url=URL.createObjectURL(await response.blob());const link=document.createElement('a');link.href=url;link.download=`Copito-${active.copies}-copias.${exp.dataset.export}`;link.click();setTimeout(()=>URL.revokeObjectURL(url),10000);toast('¡Tu archivo está listo!');}}));
bind('file-input','change',e=>upload(e.target.files[0]));$('file-input').addEventListener('cancel',()=>pendingPrompt='');bind('attach-button','click',()=>pickFile());bind('upload-library','click',()=>pickFile('editor'));bind('new-project','click',newProject);bind('hero-blank','click',blank);bind('feature-doc','click',blank);bind('tool-editor','click',blank);['feature-copies','feature-export','tool-copies','tool-convert'].forEach(id=>bind(id,'click',()=>pickFile('editor')));bind('see-all','click',async()=>{await flushSave();showView('documents');});bind('back-home','click',async()=>{await flushSave();showView('home');});bind('document-search','input',renderFiles);
bind('prompt-form','submit',async e=>{e.preventDefault();const message=$('prompt-input').value.trim();if(!attached){if(message){pickFile('editor',message);}else toast('Adjuntá un archivo o elegí «Crear un documento».');return;}await openEditor(attached);if(message)await applyPrompt(message);});$('prompt-input').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();$('prompt-form').requestSubmit();}});
document.querySelectorAll('[data-prompt]').forEach(b=>b.addEventListener('click',run(async()=>{if(attached){await openEditor(attached);await applyPrompt(b.dataset.prompt);}else pickFile('editor',b.dataset.prompt);})));bind('editor-prompt-form','submit',async e=>{e.preventDefault();const value=$('editor-prompt-input').value.trim();if(value){await applyPrompt(value);$('editor-prompt-input').value='';}});
bind('orientation-input','change',e=>{active.orientation=e.target.value;renderPaper();scheduleSave();});bind('copies-minus','click',()=>setCopies(active.copies-1));bind('copies-plus','click',()=>setCopies(active.copies+1));bind('copies-input','change',e=>setCopies(e.target.value));bind('margin-input','change',e=>{const n=Number(e.target.value);if(!Number.isFinite(n)||n<0||n>30){e.target.value=active.margin;throw Error('Elegí un margen entre 0 y 30 mm.');}active.margin=n;renderPaper();scheduleSave();});bind('body-input','input',e=>{active.body=e.target.value;renderPaper();scheduleSave();});bind('editor-name','change',e=>{active.name=e.target.value.trim()||'Documento sin título';e.target.value=active.name;scheduleSave();});bind('a4-paper','input',e=>{const el=e.target.closest('[contenteditable]');if(el){active.body=el.innerText;$('body-input').value=active.body;$('a4-paper').querySelectorAll('[contenteditable]').forEach(other=>{if(other!==el)other.textContent=active.body;});scheduleSave();}});bind('download-button','click',()=>$('download-menu').hidden=!$('download-menu').hidden);
function dialog(html){$('dialog-content').innerHTML=html;$('info-dialog').showModal();icons($('info-dialog'));}
bind('help-button','click',()=>dialog(`<span class="eyebrow">HOLA, SOY COPITO</span><h2>Un archivo. Muchas posibilidades.</h2><p>Bienvenido Papi. Estoy para ayudarte a preparar tus documentos.</p><ul><li>Adjuntá una imagen de tu galería, un PDF, Word o TXT.</li><li>Pedime «Hacé 2 copias en una hoja A4 horizontal» o elegí una cantidad y orientación en el editor.</li><li>Agregá texto, ajustá los márgenes y descargá tu archivo.</li></ul><p>Las imágenes se conservan sin recrearlas. De un PDF usamos la primera página; un Word se importa como texto editable.</p><p>Hasta 20 MB por archivo y 200 copias por hoja. Sin créditos ni cobro por mensaje.</p>`));
bind('settings-button','click',async()=>{const health=await api('/api/health');dialog(`<span class="eyebrow">TU ESPACIO PERSONAL</span><h2>Todo en su lugar.</h2><div class="settings-row">Motor de documentos <span>Local · Activo</span></div><div class="settings-row">Almacenamiento <span>SQLite · En este servidor</span></div><div class="settings-row">Procesamiento <span>OpenCV ${escapeHtml(health.opencv)}</span></div><div class="settings-row">Formato predeterminado <span>A4 · Sin márgenes</span></div><p>Copito compone tus documentos localmente. La recreación de imágenes se conecta a ComfyUI con Qwen Image Edit; requiere configurar el motor y descargar sus modelos.</p><p>La disponibilidad y calidad de la recreación dependen del motor conectado y de los recursos de tu equipo.</p><a class="primary-button" href="/docs" target="_blank" rel="noopener">Ver documentación de la API ${icon('arrow-up-right')}</a>`);});
$('info-dialog').querySelector('.dialog-close').onclick=()=>$('info-dialog').close();$('info-dialog').addEventListener('click',e=>{if(e.target===$('info-dialog')){const r=$('info-dialog').getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)$('info-dialog').close();}});
bind('delete-document','click',async()=>{await flushSave();const ident=active.id;dialog(`<span class="eyebrow">TU BIBLIOTECA</span><h2>¿Eliminar este documento?</h2><p>«${escapeHtml(active.name)}» se eliminará de este espacio.</p><button id="confirm-delete" class="primary-button">Eliminar documento</button>`);$('confirm-delete').onclick=run(async()=>{await api(`/api/documents/${ident}`,{method:'DELETE'});$('info-dialog').close();if(attached?.id===ident){attached=null;renderAttachment();}active=null;await refreshDocs();showView('documents');toast('Documento eliminado.');});});
let dragDepth=0;window.addEventListener('dragenter',e=>{if(e.dataTransfer?.types.includes('Files')){e.preventDefault();dragDepth++;$('drop-overlay').hidden=false;}});window.addEventListener('dragover',e=>{if(e.dataTransfer?.types.includes('Files'))e.preventDefault();});window.addEventListener('dragleave',e=>{e.preventDefault();dragDepth--;if(dragDepth<=0)$('drop-overlay').hidden=true;});window.addEventListener('drop',run(async e=>{e.preventDefault();dragDepth=0;$('drop-overlay').hidden=true;uploadTarget=currentView==='home'?'home':'editor';pendingPrompt='';await upload(e.dataTransfer.files[0]);}));
window.addEventListener('keydown',run(async e=>{if((e.ctrlKey||e.metaKey)&&e.key==='k'){e.preventDefault();await newProject();}if((e.ctrlKey||e.metaKey)&&e.key===','){e.preventDefault();$('settings-button').click();}if(e.key==='Escape')$('download-menu').hidden=true;}));
window.addEventListener('resize',()=>{if(currentView==='editor')renderPaper();});
function greeting(){const h=new Date().getHours();$('greeting').textContent=`Bienvenido Papi · ${h>=6&&h<12?'Buenas mañanas':h>=12&&h<20?'Buenas tardes':'Buenas noches'}`;$('greeting').previousElementSibling.innerHTML=icon(h>=6&&h<20?'sun':'moon');}greeting();setInterval(greeting,60000);run(refreshDocs)();

async function uppercaseDialog(autoGenerate=true){
 await flushSave();
 if(!active?.preview_url)throw Error('Adjuntá una imagen o un PDF para usarlo como referencia.');
 const ident=active.id;
 const settings=await api('/api/image-engine');
 dialog(`<span class="eyebrow">RECREACIÓN CON IA</span><h2>Una imagen nueva, en mayúsculas.</h2><p>Qwen Image Edit usa el original como referencia visual. Revisá las letras y los detalles: la IA puede cambiar el contenido o el diseño.</p>
 <details id="engine-details"><summary>Conectar ComfyUI local</summary><label for="engine-url">Dirección de ComfyUI</label><input id="engine-url" type="url"><button id="engine-save" class="automation-button">Guardar y comprobar</button><p>Requiere ComfyUI y los pesos de Qwen Image Edit instalados en tu equipo. Los modelos no vienen dentro de Copito.</p><a href="https://docs.comfy.org/tutorials/image/qwen/qwen-image-edit" target="_blank" rel="noopener">Ver instalación y modelos</a></details>
 <p id="engine-status" role="status">Comprobando motor…</p>
 <label for="recreate-instructions">Indicaciones adicionales (opcional)</label><textarea id="recreate-instructions" rows="2" placeholder="Conservá los dibujos, colores y distribución originales."></textarea>
 <label for="recreate-negative">Qué evitar (opcional)</label><input id="recreate-negative" placeholder="Por ejemplo: letras deformadas, sombras nuevas">
 <button id="recreate-generate" class="primary-button" disabled>Generar recreación</button>
 <div id="recreation-result" aria-live="polite"></div>`);
 $('info-dialog').classList.add('recreation-dialog');
 const container=$('recreation-result');$('engine-url').value=settings.url;
 const valid=()=>$('recreation-result')===container&&$('info-dialog').open;
 const check=async()=>{
  try{const result=await api('/api/image-engine/check',{method:'POST'});if(!valid())return false;$('engine-status').textContent=result.message;$('recreate-generate').disabled=false;return true;}
  catch(error){if(valid()){$('engine-status').textContent=error.message;$('engine-details').open=true;$('recreate-generate').disabled=true;}return false;}
 };
 $('engine-save').onclick=run(async()=>{await api('/api/image-engine',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:$('engine-url').value})});await check();});
 $('recreate-generate').onclick=run(async()=>{
  const button=$('recreate-generate');button.disabled=true;button.textContent='Generando imagen…';$('recreation-result').textContent='Puede tardar varios minutos. Copito conserva tu imagen original.';
  try{
   const result=await api(`/api/documents/${ident}/recreate`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({instructions:$('recreate-instructions').value,negative:$('recreate-negative').value})});
   if(!valid())return;
   container.innerHTML=`<div class="recreation-compare"><figure><img src="/api/documents/${ident}/original" alt="Imagen original de referencia"><figcaption>Original</figcaption></figure><figure><img src="${escapeHtml(result.preview_url)}" alt="Nueva imagen generada por IA"><figcaption>Recreación · Revisá el texto</figcaption></figure></div><button id="recreation-accept" class="primary-button">Usar en todas las copias</button>`;
   $('recreation-accept').onclick=run(async()=>{await flushSave();const doc=await api(`/api/documents/${ident}/recreate/accept`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:result.token})});if(active?.id===ident){active=doc;renderPaper();$('restore-button').hidden=false;}updateLocal(doc);if(valid())$('info-dialog').close();toast('Recreación aplicada a todas las copias.');});
  }finally{if(button.isConnected){button.disabled=false;button.textContent='Generar otra recreación';}}
 });
 if(await check()&&autoGenerate&&valid())$('recreate-generate').click();
}
bind('crop-button','click',async()=>{
 await flushSave();
 if(!active?.preview_url)throw Error('Adjuntá una imagen o un PDF para recortar.');
 const ident=active.id;
 dialog(`<span class="eyebrow">EDITAR IMAGEN</span><h2>Elegí el área de recorte.</h2><p>Arrastrá las esquinas para ajustar el área o el centro para moverla. Tu original se conserva.</p><div class="crop-stage"><img id="crop-image" alt="Imagen a recortar"><div id="crop-selection"><span class="crop-handle nw" data-corner="nw"></span><span class="crop-handle ne" data-corner="ne"></span><span class="crop-handle sw" data-corner="sw"></span><span class="crop-handle se" data-corner="se"></span></div></div><p id="crop-status" aria-live="polite">Cargando imagen…</p><div class="crop-fields"><label>Izquierda % <input type="number" id="crop-left" min="0" max="100" step="1"></label><label>Arriba % <input type="number" id="crop-top" min="0" max="100" step="1"></label><label>Derecha % <input type="number" id="crop-right" min="0" max="100" step="1"></label><label>Abajo % <input type="number" id="crop-bottom" min="0" max="100" step="1"></label></div><button id="crop-reset" type="button" class="automation-button">Seleccionar toda la imagen</button><button id="crop-apply" class="primary-button" disabled>Aplicar recorte</button>`);
 const img=$('crop-image'), stage=img.parentElement, selection=$('crop-selection'), button=$('crop-apply');
 let gesture=null, crop={left:0,top:0,right:1,bottom:1};
 function point(e){const r=img.getBoundingClientRect();return {x:Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),y:Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))};}
 function draw(){Object.assign(selection.style,{left:(crop.left*100)+'%',top:(crop.top*100)+'%',width:((crop.right-crop.left)*100)+'%',height:((crop.bottom-crop.top)*100)+'%',display:'block'});for(const key of ['left','top','right','bottom'])$(`crop-${key}`).value=Math.round(crop[key]*100);button.disabled=!img.naturalWidth||crop.right-crop.left<0.01||crop.bottom-crop.top<0.01;}
 img.onload=()=>{draw();$('crop-status').textContent='Ajustá las esquinas o los valores de abajo.';};
 img.onerror=()=>{$('crop-status').textContent='No se pudo cargar la imagen.';button.disabled=true;};
 img.src=active.preview_url;
 stage.onpointerdown=e=>{if(!img.naturalWidth||gesture)return;const corner=e.target.dataset.corner;gesture={id:e.pointerId,start:point(e),initial:{...crop},corner,move:selection.contains(e.target)&&!corner};stage.setPointerCapture(e.pointerId);e.preventDefault();};
 stage.onpointermove=e=>{if(!gesture||gesture.id!==e.pointerId)return;const p=point(e),g=gesture, min=0.01;if(g.corner){crop={...g.initial};if(g.corner.includes('w'))crop.left=Math.min(p.x,crop.right-min);else crop.right=Math.max(p.x,crop.left+min);if(g.corner.includes('n'))crop.top=Math.min(p.y,crop.bottom-min);else crop.bottom=Math.max(p.y,crop.top+min);}else if(g.move){const dx=Math.max(-g.initial.left,Math.min(1-g.initial.right,p.x-g.start.x)),dy=Math.max(-g.initial.top,Math.min(1-g.initial.bottom,p.y-g.start.y));crop={left:g.initial.left+dx,right:g.initial.right+dx,top:g.initial.top+dy,bottom:g.initial.bottom+dy};}else crop={left:Math.min(g.start.x,p.x),right:Math.max(g.start.x,p.x),top:Math.min(g.start.y,p.y),bottom:Math.max(g.start.y,p.y)};draw();};
 stage.onpointerup=e=>{if(gesture?.id===e.pointerId){gesture=null;$('crop-status').textContent=button.disabled?'Seleccioná un área mayor.':'Área seleccionada. Ajustá las esquinas o mové el centro.';}};
 stage.onpointercancel=e=>{if(gesture?.id===e.pointerId){crop=gesture.initial;gesture=null;draw();}};
 for(const key of ['left','top','right','bottom'])$(`crop-${key}`).onchange=()=>{const values=Object.fromEntries(['left','top','right','bottom'].map(k=>[k,Number($(`crop-${k}`).value)/100]));if(Object.values(values).some(v=>!Number.isFinite(v)||v<0||v>1)||values.right-values.left<0.01||values.bottom-values.top<0.01){$('crop-status').textContent='Revisá los límites del área.';draw();return;}crop=values;draw();};
 $('crop-reset').onclick=()=>{crop={left:0,top:0,right:1,bottom:1};draw();};
 button.onclick=run(async()=>{button.disabled=true;try{const doc=await api(`/api/documents/${ident}/crop`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(crop)});if(active?.id===ident){active=doc;renderPaper();$('restore-button').hidden=false;}updateLocal(doc);$('info-dialog').close();toast('Recorte aplicado.');}catch(error){button.disabled=false;throw error;}});
});
bind('adjust-button','click',async()=>{
 await flushSave();if(!active?.preview_url)throw Error('Adjuntá una imagen para editar.');const ident=active.id;
 dialog(`<span class="eyebrow">EDITAR IMAGEN</span><h2>Color y tamaño.</h2><p>Los ajustes se aplican a la imagen actual. Podés volver al original.</p><label for="adj-bright">Brillo</label><input id="adj-bright" type="range" min="0.5" max="1.5" step="0.05" value="1"><label for="adj-contrast">Contraste</label><input id="adj-contrast" type="range" min="0.5" max="1.5" step="0.05" value="1"><label for="adj-saturation">Saturación</label><input id="adj-saturation" type="range" min="0" max="2" step="0.05" value="1"><label for="adj-width">Ancho máximo en píxeles (0 = sin reducir)</label><input id="adj-width" type="number" min="0" max="10000" value="0"><button id="adj-apply" class="primary-button">Aplicar ajustes</button>`);
 $('adj-apply').onclick=run(async()=>{const doc=await api(`/api/documents/${ident}/adjust`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({brightness:Number($('adj-bright').value),contrast:Number($('adj-contrast').value),saturation:Number($('adj-saturation').value),max_width:Number($('adj-width').value)})});if(active?.id===ident){active=doc;renderPaper();$('restore-button').hidden=false;}updateLocal(doc);$('info-dialog').close();toast('Ajustes aplicados.');});
});
bind('jpeg-button','click',async()=>{await flushSave();if(!active?.preview_url)throw Error('Adjuntá una imagen.');if(window.CopitoAndroid){window.CopitoAndroid.export(active.id,'jpg');return;}const response=await fetch(`/api/documents/${active.id}/image.jpg?dpi=300`);if(!response.ok)throw Error('No se pudo guardar la imagen.');const link=document.createElement('a');link.href=URL.createObjectURL(await response.blob());link.download='Copito.jpg';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);});
bind('ocr-button','click',async()=>{
 await flushSave();if(!active?.preview_url)throw Error('Adjuntá una imagen.');
 if(!window.CopitoAndroid?.ocr)throw Error('El reconocimiento de texto está disponible en Android.');
 const ident=active.id;
 dialog(`<span class="eyebrow">RECONOCIMIENTO DE TEXTO</span><h2>Detectar texto.</h2><p>Buscando texto en la imagen…</p><div id="ocr-result" aria-live="polite"></div>`);
 const container=$('ocr-result');
 window.copitoOcrResult=run(async raw=>{
  if(!container.isConnected||!$('info-dialog').open)return;
  const data=JSON.parse(raw);if(data.id!==ident)return;
  if(data.error){container.textContent=data.error;return;}
  const lines=data.lines.slice(0,500);
  if(!lines.length){container.textContent='No encontramos texto en la imagen.';return;}
  container.innerHTML=`<p>Corregí el texto si hace falta. El fondo se rellena de forma aproximada; revisá la vista previa.</p>${lines.map((line,i)=>`<label for="ocr-line-${i}">Línea ${i+1}</label><input id="ocr-line-${i}" maxlength="1000" value="${escapeHtml(line.text)}">`).join('')}<button id="ocr-preview" class="primary-button">Ver mayúsculas</button><div id="ocr-candidate"></div>`;
  $('ocr-preview').onclick=run(async()=>{const edits=lines.map((line,i)=>({...line,text:$(`ocr-line-${i}`).value}));const result=await api(`/api/documents/${ident}/uppercase-preview`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({lines:edits})});if(!container.isConnected)return;$('ocr-candidate').innerHTML=`<p>Revisá el texto y el fondo antes de aplicar.</p><img src="${escapeHtml(result.preview_url)}" alt="Vista previa en mayúsculas" style="max-width:100%"><button id="ocr-accept" class="primary-button">Usar esta imagen</button>`;$('ocr-accept').onclick=run(async()=>{const doc=await api(`/api/documents/${ident}/recreate/accept`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:result.token})});if(active?.id===ident){active=doc;renderPaper();$('restore-button').hidden=false;}updateLocal(doc);$('info-dialog').close();toast('Mayúsculas aplicadas.');});});
 });
 window.CopitoAndroid.ocr(ident);
});
let imageJobPending = false;

function imageDialog(reference = null, description = '') {
 const editing = Boolean(reference);
 dialog(`<span class="eyebrow">ESTUDIO DE IMÁGENES</span>
 <h2>${editing ? 'Pasar a imprenta MAYÚSCULA' : 'Generar imagen con IA'}</h2>
 ${editing ? '<p>La IA intentará conservar el diseño, las palabras y los acentos. Compará el resultado con la imagen de referencia antes de aplicarlo.</p>' : ''}
 <form id="image-ai-form">
 <label for="image-provider">Motor de imagen</label>
 <select id="image-provider"><option value="openai">OpenAI Image API</option><option value="flux">${editing ? 'Qwen Image Edit' : 'FLUX.1 Schnell'} · ComfyUI / PyTorch</option></select>
 <div id="image-openai-fields"><label for="image-api-key">Clave de la API de OpenAI</label>
 <input id="image-api-key" type="password" autocomplete="off" maxlength="512" spellcheck="false">
 <p>Copito no guarda la clave. OpenAI recibe el texto${editing ? ' y la imagen de referencia' : ''}; la API puede tener costo.</p></div>
 <div id="image-flux-fields" hidden>
 <p>${editing ? 'Usá una computadora con ComfyUI y Qwen Image Edit.' : 'Usá una computadora con ComfyUI y el modelo flux1-schnell-fp8.safetensors.'}</p>
 <label for="image-engine-url">Dirección de ComfyUI</label><input id="image-engine-url" type="url" maxlength="300" placeholder="http://192.168.1.20:8188"></div>
 <label for="image-ai-prompt">${editing ? 'Indicaciones extra (opcional)' : '¿Qué imagen querés crear?'}</label>
 <textarea id="image-ai-prompt" rows="3" maxlength="2000" ${editing ? '' : 'required'}></textarea>
 <button type="submit" class="primary-button" id="image-ai-submit">${editing ? 'Crear vista previa' : 'Generar imagen'}</button>
 </form><div id="image-ai-result" aria-live="polite"></div>`);
 $('info-dialog').classList.add('recreation-dialog');
 const form = $('image-ai-form'), result = $('image-ai-result'), provider = $('image-provider');
 const prompt = $('image-ai-prompt'), key = $('image-api-key'), server = $('image-engine-url');
 const submit = $('image-ai-submit'), modal = $('info-dialog');
 const current = () => form.isConnected && modal.open;
 prompt.value = description;
 provider.onchange = run(async () => {
  const local = provider.value === 'flux';
  $('image-openai-fields').hidden = local;
  $('image-flux-fields').hidden = !local;
  if(local && !server.value) server.value = (await api('/api/image-engine')).url;
 });
 form.onsubmit = run(async event => {
  event.preventDefault();
  if(imageJobPending) throw Error('Esperá a que termine la generación anterior.');
  const text = prompt.value.trim(), motor = provider.value;
  if(!editing && !text) throw Error('Escribí qué imagen querés crear.');
  const apiKey = motor === 'openai' ? key.value.trim() : '';
  const engineUrl = server.value.trim();
  if(motor === 'flux' && !engineUrl) throw Error('Ingresá la dirección de ComfyUI.');
  imageJobPending = true;
  submit.disabled = true;
  result.textContent = 'Generando imagen… Puede tardar unos minutos.';
  const post = (url, payload, method = 'POST') => api(url, {
   method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)
  });
  try {
   if(motor === 'flux') await post('/api/image-engine', {url: engineUrl}, 'PUT');
   if(!editing) {
    const doc = await post('/api/images/generate', {prompt: text, provider: motor, api_key: apiKey || null});
    updateLocal(doc);
    if(current()) {
     modal.close();
     await openEditor(doc);
    }
    toast('Imagen generada. La encontrás en Mis documentos.');
   } else {
    const base = `/api/documents/${reference.id}`;
    const candidate = motor === 'openai'
     ? await post(`${base}/openai-uppercase`, {instructions: text, api_key: apiKey || null})
     : await post(`${base}/recreate`, {instructions: text});
    if(!current()) return;
    result.innerHTML = `<div class="recreation-compare">
    <figure><img src="${escapeHtml(reference.preview_url)}" alt="Imagen de referencia"><figcaption>Referencia</figcaption></figure>
    <figure><img src="${escapeHtml(candidate.preview_url)}" alt="Vista previa en mayúsculas"><figcaption>Vista previa · Revisá las letras</figcaption></figure>
    </div><button type="button" class="primary-button" id="image-ai-accept">Aplicar a mis copias</button>`;
    const accept = $('image-ai-accept');
    accept.onclick = run(async () => {
     accept.disabled = true;
     try {
      await flushSave();
      const doc = await post(`${base}/recreate/accept`, {token: candidate.token});
      updateLocal(doc);
      if(active?.id === doc.id) {
       active = doc;
       $('restore-button').hidden = false;
       renderPaper();
      }
      if(current()) modal.close();
      toast('Imagen aplicada a todas las copias.');
     } finally { accept.disabled = false; }
    });
   }
  } catch(error) {
   if(current()) result.textContent = error.message;
   else throw error;
  } finally {
   key.value = '';
   imageJobPending = false;
   submit.disabled = false;
  }
 });
}

bind('generate-image-button','click',()=>imageDialog(null, $('prompt-input').value.trim()));
bind('uppercase-button','click',async()=>{
 await flushSave();
 if(!active?.preview_url) throw Error('Adjuntá una imagen o un PDF para usarlo como referencia.');
 imageDialog(active);
});
bind('image-engine-button','click',()=>uppercaseDialog(false));
bind('restore-button','click',async()=>{await flushSave();const doc=await api(`/api/documents/${active.id}/restore`,{method:'POST'});active=doc;updateLocal(doc);renderPaper();$('restore-button').hidden=true;toast('Imagen original restaurada.');});
bind('print-button','click',async()=>{await flushSave();if(window.CopitoAndroid){window.CopitoAndroid.print(active.id);return;}dialog('<h2>Preparar impresión</h2><iframe id="print-frame" title="Vista previa y ajustes de impresión"></iframe>');$('info-dialog').classList.add('print-dialog');$('print-frame').src=`/api/documents/${active.id}/print`;});
$('info-dialog').addEventListener('close',()=>{$('info-dialog').classList.remove('print-dialog','recreation-dialog');$('dialog-content').innerHTML='';});

// A local MP3 is stored with Copito's data so it survives the launcher's changing port.
const welcomeMusic=$('welcome-music'),localMusic=$('local-music');
function pauseWelcomeMusic(){
 localMusic.pause();
 welcomeMusic.contentWindow?.postMessage(JSON.stringify({event:'command',func:'pauseVideo',args:[]}), 'https://www.youtube-nocookie.com');
}
function showMusicSource(local){
 const startNow=currentView==='home';
 $('remove-music').hidden=!local;
 welcomeMusic.hidden=local;localMusic.hidden=!local;
 $('music-description').textContent=local?'Tu MP3 de bienvenida':'Mix de cumbia · Fer Palacio';
 if(local){
  welcomeMusic.removeAttribute('src');
  localMusic.src='/api/music/file?v='+Date.now();
  if(startNow)localMusic.play().catch(()=>{});
 }else{
  localMusic.pause();localMusic.removeAttribute('src');localMusic.load();
  const params=new URLSearchParams({autoplay:startNow?'1':'0',playsinline:'1',enablejsapi:'1',origin:location.origin});
  welcomeMusic.src='https://www.youtube-nocookie.com/embed/nYk0l6YiCNY?'+params;
 }
}
api('/api/music').then(status=>showMusicSource(status.has_mp3)).catch(()=>showMusicSource(false));
bind('music-input','change',async e=>{
 const file=e.target.files[0];if(!file)return;
 try{
  toast('Cargando tu MP3…');const form=new FormData();form.append('file',file);
  await api('/api/music',{method:'POST',body:form});showMusicSource(true);
  toast('MP3 guardado. Si no suena, tocá reproducir.');
 }finally{e.target.value='';}
});
bind('remove-music','click',async()=>{await api('/api/music',{method:'DELETE'});showMusicSource(false);toast('MP3 quitado. Volviste al mix de YouTube.');});
