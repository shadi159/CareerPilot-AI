import React, {useEffect,useState,useRef, type FormEvent, type ReactNode} from 'react';
import {createRoot} from 'react-dom/client';
import {api, ApiError, safeLink, jobQuery} from './api';
import type {Language,User,Resume,Analysis,Profile,Job,JobSource,Match,Matches,Learning,ChatReply} from './types';
import './style.css';

const labels = {
  en:{tag:'Your next opportunity starts here.',signin:'Sign in',register:'Create account',name:'Full name',email:'Email',password:'Password',logout:'Sign out',
  resumes:'Resume & skills',jobs:'Jobs in Israel',chat:'Career assistant',courses:'Courses',upload:'Upload CV',choose:'Choose a PDF or DOCX (max 10 MB)',analyze:'Analyze',history:'Analysis history',refresh:'Refresh',
  review:'Review your skills',confirm:'Confirm',reject:'Reject',save:'Save & confirm profile',draft:'Review all skills before confirming.',restore:'Restore original draft',
  search:'Search',match:'Rank for my profile',north:'North Israel only',location:'City or region in Israel',workplace:'Work arrangement',age:'Posted within',all:'Any',remote:'Remote',hybrid:'Hybrid',onsite:'On-site',days:'days',
  open:'View official posting',course:'Learning plan',gaps:'Unconfirmed / missing skills',unknown:'Unknown',selectjob:'Select a job',ask:'Ask a question in Hebrew or English',send:'Send',
  empty:'No results yet.',processing:'Working…',error:'Something went wrong',learn:'Suggested free learning resources',matches:'Match score',scope:'Rankings are skill-based estimates, not hiring probabilities.',
  signals:'Experience / education mentions (verify in posting)',query:'Job title or technology',junior:'Junior roles only',hybridModel:'Local AI ranking',profileDetails:'Professional profile',summary:'Professional summary',education:'Education',experience:'Experience',projects:'Projects',profileReady:'Reviewed profile ready',profileRequired:'Upload, analyze and review a CV to personalize results.',truncated:'Ranking covers the latest 100 matching catalog entries.',status:'Status',delete:'Delete CV',deleteConfirm:'Delete this CV and its analyses?',select:'Select',
  workspace:'Your career workspace',subtitle:'Build a clearer path from the skills you have to the role you want.',account:'Account',loading:'Loading…',signinHint:'Password must be at least 12 characters for registration.',jobScope:'Showing jobs in Israel only',
  jobEmpty:'No matching jobs in Israel.'},
  he:{tag:'ההזדמנות הבאה שלך מתחילה כאן.',signin:'התחברות',register:'יצירת חשבון',name:'שם מלא',email:'דוא״ל',password:'סיסמה',logout:'התנתקות',
  resumes:'קורות חיים ומיומנויות',jobs:'משרות בישראל',chat:'עוזר קריירה',courses:'קורסים',upload:'העלאת קורות חיים',choose:'בחר קובץ PDF או DOCX עד 10 MB',analyze:'ניתוח',history:'היסטוריית ניתוחים',refresh:'רענון',
  review:'סקירת מיומנויות',confirm:'אישור',reject:'דחייה',save:'שמירה ואישור פרופיל',draft:'יש לסקור את כל המיומנויות לפני האישור.',restore:'שחזור טיוטה מקורית',
  search:'חיפוש',match:'דירוג לפי הפרופיל שלי',north:'צפון הארץ בלבד',location:'עיר או אזור בישראל',workplace:'סוג עבודה',age:'פורסם במהלך',all:'הכל',remote:'מרחוק',hybrid:'היברידי',onsite:'במשרד',days:'ימים',
  open:'פתיחת המשרה הרשמית',course:'תוכנית לימוד',gaps:'מיומנויות שטרם אושרו / חסרות',unknown:'לא ידוע',selectjob:'בחירת משרה',ask:'שאל שאלה בעברית או באנגלית',send:'שליחה',
  empty:'אין תוצאות עדיין.',processing:'בתהליך…',error:'אירעה שגיאה',learn:'מקורות לימוד חינמיים מומלצים',matches:'ציון התאמה',scope:'הדירוג מבוסס על מיומנויות ואינו הסתברות לקבלה לעבודה.',
  signals:'אזכורי ניסיון והשכלה (יש לאמת במשרה)',query:'תפקיד או טכנולוגיה',junior:'משרות ג׳וניור בלבד',hybridModel:'דירוג AI מקומי',profileDetails:'פרופיל מקצועי',summary:'תקציר מקצועי',education:'השכלה',experience:'ניסיון',projects:'פרויקטים',profileReady:'פרופיל מאושר מוכן',profileRequired:'העלה, נתח וסקור קורות חיים לקבלת התאמה אישית.',truncated:'הדירוג מבוסס על 100 הרשומות העדכניות ביותר.',status:'סטטוס',delete:'מחיקת קורות חיים',deleteConfirm:'למחוק את קורות החיים וכל הניתוחים שלהם?',select:'בחירה',
  workspace:'מרכז הקריירה שלך',subtitle:'דרך ברורה יותר מהמיומנויות שלך לתפקיד הבא.',account:'חשבון',loading:'טוען…',signinHint:'להרשמה יש לבחור סיסמה באורך 12 תווים לפחות.',jobScope:'מוצגות משרות בישראל בלבד',
  jobEmpty:'לא נמצאו משרות מתאימות בישראל.'}
} as const;
type Text = typeof labels[Language];
const request = (body:unknown, method='POST'):RequestInit => ({method,body:JSON.stringify(body)});
function Link({url,children}:{url:string,children:ReactNode}) {
  const href=safeLink(url);
  return href?<a href={href} target="_blank" rel="noopener noreferrer">{children}</a>:<span>{children}</span>;
}
interface GoogleIdentity {
  initialize(options:{client_id:string,nonce:string,callback:(reply:{credential:string})=>void,auto_select:boolean}):void;
  renderButton(parent:HTMLElement,options:{theme:string,size:string}):void;
}
function GoogleSignIn({onToken,onError}:{onToken:(token:string)=>void,onError:(message:string)=>void}) {
  const ref=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    let active=true;
    let script:HTMLScriptElement|undefined;
    async function start(){
      const config=await api<{client_id:string|null}>('/api/v1/auth/google/config');
      if(!config.client_id||!active)return;
      const challenge=await api<{nonce:string}>('/api/v1/auth/google/challenge','',{method:'POST'});
      if(!active)return;
      const initialize=()=>{
        if(!active||!ref.current)return;
        const identity=(window as unknown as {google?:{accounts:{id:GoogleIdentity}}}).google?.accounts.id;
        if(!identity)return;
        identity.initialize({client_id:config.client_id!,nonce:challenge.nonce,auto_select:false,
          callback:async ({credential})=>{
            if(!active)return;
            try{
              const data=await api<{access_token:string}>('/api/v1/auth/google','',request({credential,nonce:challenge.nonce}));
              if(active)onToken(data.access_token);
            }catch(e){if(active)onError(e instanceof Error?e.message:'Google sign-in failed');}
          }});
        ref.current.replaceChildren();
        identity.renderButton(ref.current,{theme:'outline',size:'large'});
      };
      if((window as unknown as {google?:unknown}).google)initialize();
      else {
        script=document.createElement('script');script.src='https://accounts.google.com/gsi/client';script.async=true;
        script.onload=initialize;script.onerror=()=>{if(active)onError('Google sign-in unavailable');};
        document.head.append(script);
      }
    }
    void start().catch(e=>{if(active)onError(e instanceof Error?e.message:'Google sign-in unavailable');});
    return ()=>{active=false;script?.remove();};
  },[onToken,onError]);
  return <div ref={ref} className="google-button"/>;
}
function Login({t,onToken}:{t:Text,onToken:(token:string)=>void}) {
  const [register,setRegister]=useState(false),[name,setName]=useState(''),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
  async function submit(e:FormEvent) {
    e.preventDefault();setBusy(true);setError('');
    try {
      if(register) await api('/api/v1/auth/register','',request({email,full_name:name,password}));
      const data=await api<{access_token:string}>('/api/v1/auth/login','',request({email,password}));
      setPassword('');onToken(data.access_token);
    } catch(e){setError(e instanceof Error?e.message:t.error);} finally{setBusy(false);}
  }
  return <div className="login"><section><span className="eyebrow">CAREERPILOT AI</span><h1>{t.tag}</h1><p>{t.subtitle}</p></section>
    <form className="panel" onSubmit={submit}><h2>{register?t.register:t.signin}</h2>
    {register&&<label>{t.name}<input autoComplete="name" required maxLength={150} value={name} onChange={e=>setName(e.target.value)}/></label>}
    <label>{t.email}<input type="email" autoComplete="email" required value={email} onChange={e=>setEmail(e.target.value)}/></label>
    <label>{t.password}<input type="password" autoComplete={register?'new-password':'current-password'} required minLength={register?12:1} maxLength={128} value={password} onChange={e=>setPassword(e.target.value)}/></label>
    {register&&<small>{t.signinHint}</small>}{error&&<p role="alert" className="error">{error}</p>}
    <button disabled={busy}>{busy?t.processing:register?t.register:t.signin}</button>
    <button type="button" className="secondary" onClick={()=>{setRegister(!register);setError('');setPassword('')}}>{register?t.signin:t.register}</button><GoogleSignIn onToken={onToken} onError={setError}/></form></div>;
}
function Dashboard({t,language,token,logout}:{t:Text,language:Language,token:string,logout:()=>void}) {
  const [user,setUser]=useState<User>(),[tab,setTab]=useState<'resumes'|'jobs'|'chat'|'courses'>('resumes'),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const [resumes,setResumes]=useState<Resume[]>([]),[selectedResume,setSelectedResume]=useState(''),[analyses,setAnalyses]=useState<Analysis[]>([]),[analysis,setAnalysis]=useState<Analysis>(),[profile,setProfile]=useState<Profile>();
  const [file,setFile]=useState<File>(),[jobs,setJobs]=useState<Job[]>([]),[matches,setMatches]=useState<Matches>(),[learning,setLearning]=useState<Learning>(),[selectedJob,setSelectedJob]=useState('');
  const [location,setLocation]=useState(''),[north,setNorth]=useState(false),[workplace,setWorkplace]=useState(''),[age,setAge]=useState('14'),[query,setQuery]=useState(''),[junior,setJunior]=useState(false),[hybridModel,setHybridModel]=useState(false);
  const [sources,setSources]=useState<JobSource[]>([]),[catalog,setCatalog]=useState<Learning['resources']>([]),[courseQuery,setCourseQuery]=useState('');
  const [hasSearched,setHasSearched]=useState(false);
  const [question,setQuestion]=useState(''),[chat,setChat]=useState<{question:string,reply:ChatReply}[]>([]);
  const call=<T,>(path:string,init?:RequestInit)=>api<T>('/api/v1'+path,token,init);
  async function run(action:()=>Promise<void>){setError('');setBusy(true);try{await action();}catch(e){if(e instanceof ApiError&&e.status===401)logout();else setError(e instanceof Error?e.message:t.error);}finally{setBusy(false);}}
  const loadResumes=async()=>setResumes((await call<{items:Resume[]}>('/resumes')).items);
  useEffect(()=>{void run(async()=>{setUser(await call<User>('/auth/me'));await loadResumes();setSources(await call<JobSource[]>('/jobs/sources'));});},[token]);
  useEffect(()=>{if(!analysis||!['pending','processing'].includes(analysis.status))return;
    const timer=window.setTimeout(()=>{void run(()=>loadAnalysis(analysis.id));},2500);
    return ()=>window.clearTimeout(timer);
  },[analysis]);
  async function loadHistory(id:string){setSelectedResume(id);setAnalysis(undefined);setProfile(undefined);setMatches(undefined);setLearning(undefined);
    setAnalyses((await call<{items:Analysis[]}>('/resumes/'+id+'/analyses')).items);}
  async function loadAnalysis(id:string){const a=await call<Analysis>('/analyses/'+id);setAnalysis(a);if(a.status==='completed')setProfile(await call<Profile>('/analyses/'+id+'/profile'));}
  async function upload(){if(!file)return;const body=new FormData();body.append('file',file);const r=await call<Resume>('/resumes',{method:'POST',body});setFile(undefined);await loadResumes();await loadHistory(r.id);}
  async function analyze(){const a=await call<Analysis>('/resumes/'+selectedResume+'/analyses',{method:'POST'});setProfile(undefined);setAnalysis(a);}
  async function saveProfile(){if(!profile||!analysis)return;const path='/analyses/'+analysis.id+'/profile';const updated=await call<Profile>(path,request({revision:profile.revision,profile_data:profile.profile_data},'PUT'));setProfile(updated);setProfile(await call<Profile>(path+'/confirm',request({revision:updated.revision})));setMatches(undefined);setLearning(undefined);}
  async function restore(){if(!analysis||!profile)return;setProfile(await call<Profile>('/analyses/'+analysis.id+'/profile?revision='+profile.revision,{method:'DELETE'}));setMatches(undefined);setLearning(undefined);}
  const ready=profile?.review_status==='reviewed'&&analysis?.status==='completed';
  async function find(rank:boolean){setLearning(undefined);setSelectedJob('');const params=new URLSearchParams(jobQuery(location,north,workplace,age));if(query.trim())params.set("query",query.trim());if(junior)params.set("junior","true");if(rank&&hybridModel)params.set("method","hybrid");const q=params.toString();if(rank&&analysis&&ready){setMatches(await call<Matches>('/analyses/'+analysis.id+'/matches?'+q));setJobs([]);}else{setJobs(await call<Job[]>('/jobs?'+q));setMatches(undefined);}setHasSearched(true);}
  async function getLearning(id:string){if(!analysis||!ready)return;setSelectedJob(id);setLearning(await call<Learning>('/analyses/'+analysis.id+'/jobs/'+id+'/learning'));}
  async function ask(){if(!question.trim())return;const reply=await call<ChatReply>('/chat',request({message:question,language,analysis_id:ready?analysis?.id:null,job_id:selectedJob||null,max_age_days:age?Number(age):null}));setChat(prev=>[...prev,{question,reply}]);setQuestion('');}
  const jobCard=(j:Job,m?:Match)=><article className="job" key={j.id}><div><p className="eyebrow">{j.company}{j.discovery_source?' · '+(sources.find(s=>s.key===j.discovery_source)?.name??j.discovery_source):''}</p><h3>{j.title}</h3><p>{j.location||t.unknown} · {j.workplace==='unknown'?t.unknown:j.workplace} · {j.published_at?new Date(j.published_at).toLocaleDateString(language):t.unknown}</p>
    {m&&<><strong>{t.matches}: {m.score===null?t.unknown:m.score+'%'}</strong><p>{t.gaps}: {m.unconfirmed_or_missing_skills.join(', ')||'—'}</p><p>{t.signals}: {[...m.requirement_signals.experience_mentions,...m.requirement_signals.education_mentions].join(', ')||t.unknown}</p></>}</div>
    <div className="actions"><Link url={j.url}>{t.open}</Link><button className="secondary" disabled={!ready||busy} onClick={()=>void run(()=>getLearning(j.id))}>{t.course}</button></div></article>;
  const planCard=(p:Learning)=><section className="panel learning break-words"><h3>{t.learn}</h3><p>{language==='he'?'חומר הלימוד חינמי; תעודות ומשאבי מחשוב אופציונליים עשויים לעלות כסף.':'Free learning material; optional certificates and compute can have separate costs.'}</p><p>{t.gaps}: {p.unconfirmed_or_missing_skills.join(', ')||'—'}</p>{p.resources.map(r=><article key={r.url}><Link url={r.url}>{r.title}</Link><p>{r.provider} · {r.covers.join(', ')}</p></article>)}{p.uncovered_skills.length>0&&<p>{t.unknown}: {p.uncovered_skills.join(', ')}</p>}</section>;
  return <><div className="hero"><span className="eyebrow">CAREERPILOT AI · {t.account}</span><h1>{user?.full_name||t.workspace}</h1><p>{t.subtitle}</p><button className="secondary" onClick={logout}>{t.logout}</button></div>
  <nav>{(['resumes','jobs','courses','chat'] as const).map(k=><button key={k} className={tab===k?'':'secondary'} onClick={()=>{setTab(k);setError('');if(k==='courses'&&!catalog.length)void run(async()=>setCatalog(await call<Learning['resources']>('/analyses/learning/catalog')))}}>{t[k]}</button>)}</nav>
  <p className={ready?'status ready':'status'}>{ready?t.profileReady:t.profileRequired}</p>{error&&<div role="alert" className="error">{error}</div>}{busy&&<p role="status">{t.processing}</p>}
  {tab==='resumes'&&<div className="grid"><section className="panel"><h2>{t.upload}</h2><label>{t.choose}<input type="file" accept=".pdf,.docx" onChange={e=>setFile(e.target.files?.[0])}/></label><button disabled={!file||busy} onClick={()=>void run(upload)}>{t.upload}</button>
  <h3>{t.resumes}</h3>{resumes.map(r=><div className="row" key={r.id}><button className={r.id===selectedResume?'':'secondary'} onClick={()=>void run(()=>loadHistory(r.id))}>{r.original_filename}</button><button className="danger" disabled={busy} onClick={()=>{if(window.confirm(t.deleteConfirm))void run(async()=>{await call('/resumes/'+r.id,{method:'DELETE'});if(selectedResume===r.id){setSelectedResume('');setAnalysis(undefined);setProfile(undefined);setAnalyses([]);}await loadResumes();});}}>{t.delete}</button></div>)}
  {selectedResume&&<><button disabled={busy} onClick={()=>void run(analyze)}>{t.analyze}</button><h3>{t.history}</h3>{analyses.map(a=><button key={a.id} className="secondary" onClick={()=>void run(()=>loadAnalysis(a.id))}>{a.status} · {a.id.slice(0,8)}</button>)}<button className="secondary" onClick={()=>void run(()=>loadHistory(selectedResume))}>{t.refresh}</button></>}
  {analysis&&<p>{t.status}: {analysis.status} {analysis.error_message||''}</p>}</section>
  <section className="panel"><h2>{t.review}</h2>{profile?<><details><summary>{t.profileDetails}</summary>
  <label>{t.summary}<textarea rows={3} maxLength={10000} value={((profile.profile_data.professional_summary as {text?:string|null}|undefined)?.text)||''}
  onChange={e=>setProfile({...profile,review_status:'draft',profile_data:{...profile.profile_data,professional_summary:{...(profile.profile_data.professional_summary as object),text:e.target.value||null}}})}/></label>
  {(['education','experience','projects'] as const).map(key=><div key={key}><h3>{t[key]}</h3>{(Array.isArray(profile.profile_data[key])?profile.profile_data[key] as Record<string,unknown>[]:[]).map((row,index)=><p key={index}>{['institution','degree','field_of_study','company','job_title','name'].map(field=>typeof row[field]==='string'?row[field]:'').filter(Boolean).join(' · ')||'—'}</p>)}</div>)}
  </details><p>{t.draft}</p><div className="skills">{profile.profile_data.skills.map((s,i)=><div key={s.normalized_name} className="skill"><span>{s.name} <small>{s.source}</small></span><select aria-label={s.name} value={s.review_status} onChange={e=>{const review_status=e.target.value;setProfile({...profile,review_status:'draft',profile_data:{...profile.profile_data,skills:profile.profile_data.skills.map((v,n)=>n===i?{...v,review_status}:v)}});}}><option value="unreviewed">—</option><option value="confirmed">{t.confirm}</option><option value="rejected">{t.reject}</option></select></div>)}</div>
  <button disabled={busy||profile.profile_data.skills.some(s=>s.review_status==='unreviewed')} onClick={()=>void run(saveProfile)}>{t.save}</button><button className="secondary" disabled={busy} onClick={()=>void run(restore)}>{t.restore}</button></>:<p>{t.empty}</p>}</section></div>}
  {tab==='jobs'&&<section className="panel"><h2>{t.jobs}</h2><p>{t.jobScope}</p><details><summary>{language==='he'?'מקורות חיפוש נוספים':'More job sources'}</summary><p>{language==='he'?'קישורים ישירים לחיפוש. משרות מאומתות מיובאות לקטלוג; אין סריקה אוטומטית של אתרים מוגבלים.':'Direct search links. Verified listings can be imported into the catalog; restricted sites are not automatically scraped.'}</p><div className="actions">{sources.map(s=><Link key={s.key} url={s.url}>{s.name}</Link>)}</div></details><div className="filters"><label>{t.query}<input value={query} onChange={e=>setQuery(e.target.value)} maxLength={100}/></label><label className="check"><input type="checkbox" checked={junior} onChange={e=>setJunior(e.target.checked)}/>{t.junior}</label><label className="check"><input type="checkbox" checked={hybridModel} onChange={e=>setHybridModel(e.target.checked)}/>{t.hybridModel}</label><label>{t.location}<input value={location} onChange={e=>setLocation(e.target.value)}/></label><label className="check"><input type="checkbox" checked={north} onChange={e=>setNorth(e.target.checked)}/>{t.north}</label><label>{t.workplace}<select value={workplace} onChange={e=>setWorkplace(e.target.value)}><option value="">{t.all}</option>{(['remote','hybrid','onsite'] as const).map(v=><option key={v} value={v}>{t[v]}</option>)}</select></label>
  <label>{t.age}<select value={age} onChange={e=>setAge(e.target.value)}><option value="">{t.all}</option>{[7,14,30].map(d=><option key={d} value={d}>{d} {t.days}</option>)}</select></label></div><div className="actions"><button disabled={busy} onClick={()=>void run(()=>find(false))}>{t.search}</button><button disabled={busy||!ready} onClick={()=>void run(()=>find(true))}>{t.match}</button></div>
  {matches&&<p>{t.scope} {matches.truncated?t.truncated:''}</p>}{matches?matches.items.map(m=>jobCard(m.job,m)):jobs.map(j=>jobCard(j))}{!jobs.length&&!matches?.items.length&&
  <p>{hasSearched?t.jobEmpty:t.empty}</p>}{learning&&planCard(learning)}</section>}
  {tab==='courses'&&<section className="panel"><h2>{t.learn}</h2><p>{language==='he'?'חומרי לימוד חינמיים; חשבון, תעודה או משאבי מחשוב אופציונליים עשויים לכלול תנאים נפרדים. להמלצות מותאמות אישית, בחר משרה לאחר אישור פרופיל קורות החיים.':'Free learning materials; optional accounts, certificates and compute may have separate conditions. For personalized learning, select a job after reviewing your CV profile.'}</p><label>{t.search}<input value={courseQuery} onChange={e=>setCourseQuery(e.target.value)} maxLength={100}/></label>{catalog.filter(r=>[r.title,r.provider,...r.covers].join(' ').toLowerCase().includes(courseQuery.toLowerCase().trim())).map(r=><article className="job" key={r.url}><div><h3><Link url={r.url}>{r.title}</Link></h3><p>{r.provider} · {r.covers.join(', ')}</p></div></article>)}{learning&&planCard(learning)}</section>}
  {tab==='chat'&&<section className="panel chat space-y-3"><h2>{t.chat}</h2>{chat.map((m,i)=><div key={i}><p className="bubble user">{m.question}</p><p className="bubble">{m.reply.answer} <small>({m.reply.method})</small></p>{m.reply.jobs.map(j=>jobCard(j))}{m.reply.matches?.items.map(m=>jobCard(m.job,m))}{m.reply.learning&&planCard(m.reply.learning)}{m.reply.courses?.map(r=><article key={r.url}><Link url={r.url}>{r.title}</Link><p>{r.provider} · {r.covers.join(", ")}</p></article>)}</div>)}<form className="actions" onSubmit={e=>{e.preventDefault();void run(ask)}}><input aria-label={t.ask} placeholder={t.ask} value={question} maxLength={1000} onChange={e=>setQuestion(e.target.value)} required/><button disabled={busy}>{t.send}</button></form>{learning&&planCard(learning)}</section>}</>;
}
function App(){const [language,setLanguage]=useState<Language>('en'),[token,setToken]=useState('');const t=labels[language];
  useEffect(()=>{document.documentElement.lang=language;document.documentElement.dir=language==='he'?'rtl':'ltr';},[language]);
  return <main className="min-h-screen"><header><div className="brand"><span>CP</span>CareerPilot <b>AI</b></div><button className="secondary" onClick={()=>setLanguage(language==='en'?'he':'en')}>{language==='en'?'עברית':'English'}</button></header>
  {token?<Dashboard key={token} token={token} t={t} language={language} logout={()=>setToken('')}/>:<Login t={t} onToken={setToken}/>}</main>;}
createRoot(document.getElementById('root')!).render(<React.StrictMode><App/></React.StrictMode>);
