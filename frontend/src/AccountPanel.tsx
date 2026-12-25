import {useEffect,useRef,useState,type FormEvent} from 'react';
import {UserRound,History,X,ArrowRight,Mail,ShieldCheck,Trash2,LogOut,ChevronLeft,LoaderCircle} from 'lucide-react';
import {request,setCsrfToken,type Answer} from './api';

export type AccountUser={id:string;email:string;name:string;email_verified:boolean;history_enabled:boolean};
export type SavedMessage={role:'user'|'assistant';content:string;language:'en'|'hi';result?:Answer};
type Conversation={id:string;title:string;updated_at:string};
type Mode='login'|'register'|'forgot'|'verify'|'reset'|'account'|'history';
type Props={onUser:(user:AccountUser|null)=>void;onOpen:(id:string,messages:SavedMessage[])=>void;onDeleted:(id?:string)=>void;onReady:(ready:boolean)=>void;revision:number};

export default function AccountPanel({onUser,onOpen,onDeleted,onReady,revision}:Props){
  const [user,setUser]=useState<AccountUser|null>(null),[available,setAvailable]=useState<boolean|null>(null);
  const [open,setOpen]=useState(false),[mode,setMode]=useState<Mode>('login');
  const [email,setEmail]=useState(''),[password,setPassword]=useState(''),[confirm,setConfirm]=useState(''),[name,setName]=useState('');
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[message,setMessage]=useState('');
  const [items,setItems]=useState<Conversation[]>([]),[confirmDelete,setConfirmDelete]=useState<string|null>(null),[deleteAccount,setDeleteAccount]=useState(false);
  const dialog=useRef<HTMLDialogElement>(null),code=useRef(''),notified=useRef(onUser);
  notified.current=onUser;
  const updateUser=(value:AccountUser|null)=>{setUser(value);notified.current(value);};
  const perform=async(fn:()=>Promise<void>)=>{setBusy(true);setError('');setMessage('');try{await fn();}catch(e){setError((e as Error).message);}finally{setBusy(false);setPassword('');setConfirm('');}};
  const changeMode=(next:Mode)=>{setMode(next);setError('');setMessage('');setPassword('');setConfirm('');setConfirmDelete(null);setDeleteAccount(false);};
  useEffect(()=>{
    let active=true;
    request<{available:boolean;user:AccountUser|null;csrf:string|null}>('/auth/session').then(r=>{
      if(active){setAvailable(r.available);setCsrfToken(r.csrf);setUser(r.user);notified.current(r.user);}
    }).catch(()=>{if(active)setAvailable(false);}).finally(()=>{if(active)onReady(true);});
    const params=new URLSearchParams(location.search),action=params.get('mode'),oob=params.get('oobCode');
    if(oob && (action==='verifyEmail'||action==='resetPassword')){
      code.current=oob;setMode(action==='verifyEmail'?'verify':'reset');setOpen(true);
      // Remove one-time codes from the address bar and browser referrers immediately.
      window.history.replaceState(null,'',location.pathname);
    }
    return()=>{active=false;};
  },[]);
  useEffect(()=>{
    if(open){if(dialog.current&&!dialog.current.open)dialog.current.showModal();const previous=document.body.style.overflow;document.body.style.overflow='hidden';return()=>{document.body.style.overflow=previous;};}
    dialog.current?.close();setPassword('');setConfirm('');
  },[open]);
  const loadHistory=async()=>{const r=await request<{conversations:Conversation[]}>('/history?limit=50');setItems(r.conversations);};
  useEffect(()=>{if(open&&mode==='history'&&user)perform(loadHistory);},[open,mode,revision]);
  const submit=(event:FormEvent)=>{
    event.preventDefault();
    if((mode==='register'||mode==='reset')&&password!==confirm){setError('The two passwords do not match.');return;}
    perform(async()=>{
      if(mode==='register'){
        const r=await request<{message:string}>('/auth/register',{email,password,name});setMessage(r.message);setMode('login');
      }else if(mode==='login'){
        const r=await request<{user:AccountUser;csrf:string}>('/auth/login',{email,password});setCsrfToken(r.csrf);updateUser(r.user);setMode('account');setMessage('Signed in. Choose whether to save your chats.');
      }else if(mode==='forgot'){
        const r=await request<{message:string}>('/auth/forgot-password',{email});setMessage(r.message);
      }else if(mode==='verify'){
        const r=await request<{message:string}>('/auth/verify-email',{code:code.current});code.current='';setMessage(r.message);setMode('login');
      }else if(mode==='reset'){
        const r=await request<{message:string}>('/auth/reset-password',{code:code.current,password});code.current='';setCsrfToken(null);updateUser(null);setMessage(r.message);setMode('login');
      }
    });
  };
  const signout=()=>perform(async()=>{await request('/auth/logout',{});setCsrfToken(null);updateUser(null);setItems([]);setOpen(false);});
  const title=mode==='history'?'Your conversations':mode==='account'?'Your account':mode==='register'?'A space of your own':mode==='forgot'?'Reset your password':mode==='verify'?'Verify your email':mode==='reset'?'Choose a new password':'Welcome back';
  return <>
    {user&&<button className="account-trigger history-trigger" aria-label="Open saved history" onClick={()=>{changeMode('history');setOpen(true);}}><History size={18}/><span>History</span></button>}
    <button className="account-trigger" aria-label={user?'Open account':'Sign in or create account'} onClick={()=>{changeMode(user?'account':'login');setOpen(true);}}><UserRound size={18}/><span>{user?'Account':'Sign in'}</span></button>
    <dialog className="account-dialog" ref={dialog} aria-labelledby="account-title" onCancel={e=>{e.preventDefault();if(!busy)setOpen(false);}} onClick={e=>{if(e.target===e.currentTarget&&!busy){const r=e.currentTarget.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)setOpen(false);}}}>
      <div className="account-dialog-top"><span><ShieldCheck size={16}/>Personal & private</span><button className="facility-close" aria-label="Close account dialog" disabled={busy} onClick={()=>setOpen(false)}><X size={20}/></button></div>
      <div className="account-content">
        <div className="account-heading"><span className="account-emblem">{mode==='history'?<History size={26}/>:<UserRound size={26}/>}</span><h2 id="account-title">{title}</h2></div>
        {available===false?<div className="account-unavailable"><h3>Accounts aren't connected yet</h3><p>Guest chat is available. Account storage and email verification need to be configured before you can sign in or save history.</p><button className="button primary" onClick={()=>setOpen(false)}>Continue as guest</button></div>:<>
          {error&&<p className="error" role="alert">{error}</p>}
          {message&&<p className="account-success" role="status">{message}</p>}
          {busy&&<p className="account-working" role="status"><LoaderCircle size={16}/>Working securely…</p>}
          {mode==='account'&&user?<>
            <div className="account-identity"><strong>{user.name||'Medibot member'}</strong><span>{user.email}</span><small><ShieldCheck size={13}/>Email verified</small></div>
            <label className="save-history-choice"><input type="checkbox" checked={user.history_enabled} disabled={busy} onChange={e=>{const enabled=e.target.checked;const previous=user;updateUser({...user,history_enabled:enabled});perform(async()=>{let r:{user:AccountUser};try{r=await request<{user:AccountUser}>('/auth/preferences',{history_enabled:enabled});}catch(error){updateUser(previous);throw error;}updateUser(r.user);setMessage(enabled?'New chat messages will be saved to your account.':'Future chats will stay in this tab only. Existing history remains until you delete it.');});}}/><span><strong>Save my chat history</strong><small>Stores questions, answers and source links in your account. Reports and photos aren't saved.</small></span></label>
            <div className="account-action-list">
              <button onClick={()=>changeMode('history')}><History size={17}/>View saved conversations<ArrowRight size={16}/></button>
              <button disabled={busy} onClick={signout}><LogOut size={17}/>Sign out</button>
              <button disabled={busy} onClick={()=>perform(async()=>{await request('/auth/logout-all',{});setCsrfToken(null);updateUser(null);setOpen(false);})}><ShieldCheck size={17}/>Sign out on all devices</button>
            </div>
            <div className="account-danger">
              {!deleteAccount?<button className="text-button" onClick={()=>setDeleteAccount(true)}>Delete my account and saved chats</button>:<form onSubmit={e=>{e.preventDefault();perform(async()=>{await request('/auth/delete-account',{password});setCsrfToken(null);updateUser(null);setItems([]);onDeleted();setOpen(false);});}}><p>This permanently deletes your account and saved conversations. Enter your password to confirm.</p><label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required maxLength={128} autoComplete="current-password"/></label><button className="button danger" disabled={busy}>Permanently delete account</button><button type="button" className="text-button" onClick={()=>{setDeleteAccount(false);setPassword('');}}>Cancel</button></form>}
            </div>
          </>:mode==='history'&&user?<>
            <button className="text-button" onClick={()=>changeMode('account')}><ChevronLeft size={15}/>Account settings</button>
            <p className="small-muted">{user.history_enabled?'New chats are being saved.':'Saving is off. You can still open or delete earlier chats.'}</p>
            {!busy&&!items.length&&<div className="history-empty"><History size={32}/><h3>No saved conversations yet</h3><p>Enable Save my chat history in account settings, then start a conversation.</p></div>}
            <div className="history-list">{items.map(item=><article key={item.id}><button className="history-open" disabled={busy} onClick={()=>perform(async()=>{const r=await request<{messages:SavedMessage[]}>('/history/'+item.id);onOpen(item.id,r.messages);setOpen(false);})}><strong>{item.title}</strong><span>{new Date(item.updated_at).toLocaleDateString()}</span></button><button className="history-delete" aria-label={'Delete conversation '+item.title} disabled={busy} onClick={()=>setConfirmDelete(item.id)}><Trash2 size={16}/></button>{confirmDelete===item.id&&<div className="history-confirm"><span>Delete this conversation?</span><button onClick={()=>perform(async()=>{await request('/history/'+item.id+'/delete',{});onDeleted(item.id);await loadHistory();setConfirmDelete(null);})}>Delete</button><button onClick={()=>setConfirmDelete(null)}>Cancel</button></div>}</article>)}</div>
            {!!items.length&&<div className="account-danger">{confirmDelete==='all'?<div className="history-confirm"><span>Delete all saved chats permanently?</span><button disabled={busy} onClick={()=>perform(async()=>{await request('/history/delete-all',{});onDeleted();await loadHistory();setConfirmDelete(null);})}>Delete all</button><button onClick={()=>setConfirmDelete(null)}>Cancel</button></div>:<button className="text-button" onClick={()=>setConfirmDelete('all')}>Delete all history</button>}</div>}
          </>:<>
            <p className="account-intro">{mode==='register'?'Create an account to keep your conversations together. Verify your email before signing in.':mode==='forgot'?'We’ll email you a secure link. The response is the same whether an account exists or not.':mode==='verify'?'Confirm the email link to finish verification. You will then be able to sign in.':mode==='reset'?'Use a unique passphrase with at least 12 characters.':'Sign in to access your private conversations. You can also continue using guest chat.'}</p>
            <form className="account-form" onSubmit={submit}>
              {mode==='register'&&<label>Display name<input value={name} onChange={e=>setName(e.target.value)} required minLength={1} maxLength={80} autoComplete="name"/></label>}
              {['login','register','forgot'].includes(mode)&&<label>Email address<input type="email" value={email} onChange={e=>setEmail(e.target.value)} required maxLength={254} autoComplete="email" inputMode="email"/></label>}
              {['login','register','reset'].includes(mode)&&<label>{mode==='reset'?'New password':'Password'}<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required minLength={mode==='login'?1:12} maxLength={128} autoComplete={mode==='login'?'current-password':'new-password'}/></label>}
              {['register','reset'].includes(mode)&&<label>Confirm password<input type="password" value={confirm} onChange={e=>setConfirm(e.target.value)} required minLength={12} maxLength={128} autoComplete="new-password"/></label>}
              <button className="button primary" disabled={busy||available===null}>{mode==='register'?'Create account':mode==='forgot'?'Send reset link':mode==='verify'?'Verify email':mode==='reset'?'Set new password':'Sign in'}<ArrowRight size={17}/></button>
            </form>
            {mode==='login'&&<div className="account-switches"><button onClick={()=>changeMode('register')}>Create an account</button><button onClick={()=>changeMode('forgot')}>Forgot password?</button><button disabled={busy||!email||!password} onClick={()=>perform(async()=>{const r=await request<{message:string}>('/auth/resend-verification',{email,password});setMessage(r.message);})}><Mail size={14}/>Resend verification</button></div>}
            {mode!=='login'&&<button className="text-button" onClick={()=>changeMode('login')}><ChevronLeft size={15}/>Back to sign in</button>}
          </>}
        </>}
        <p className="account-privacy"><a href="/privacy.html" target="_blank" rel="noopener noreferrer">Privacy</a> · <a href="/terms.html" target="_blank" rel="noopener noreferrer">Terms</a> · No reports or photos stored</p>
      </div>
    </dialog>
  </>;
}
