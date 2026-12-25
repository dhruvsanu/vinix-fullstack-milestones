const $=id=>document.getElementById(id);
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
const button=(label,callback,cls)=>{const e=node('button',label,cls);e.type='button';e.onclick=callback;return e};
const money=n=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format(n/100);
let items=[],category='All',cart={},lastOrder='',toastTimer;
try{const saved=JSON.parse(localStorage.getItem('market-cart')||'{}');if(saved&&typeof saved==='object'&&!Array.isArray(saved))cart=saved;lastOrder=localStorage.getItem('market-order')||''}catch{}
async function api(path,payload){const r=await fetch(path,payload===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const data=await r.json();if(!r.ok)throw Error(data.error||'Request failed');return data}
function toast(text){$('toast').textContent=text;$('toast').classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.remove('show'),3000)}
const amount=()=>items.reduce((sum,p)=>sum+(cart[p.id]||0)*p.price,0);
function sync(){for(const k of Object.keys(cart)){const p=items.find(x=>x.id===Number(k));const q=Number(cart[k]);if(!p||!Number.isInteger(q)||q<=0||!p.stock)delete cart[k];else cart[k]=Math.min(q,p.stock,99)}try{localStorage.setItem('market-cart',JSON.stringify(cart));localStorage.setItem('market-order',lastOrder)}catch{}$('bag-count').textContent=Object.values(cart).reduce((a,b)=>a+b,0);$('subtotal').textContent=money(amount());$('checkout-total').textContent=money(amount());$('checkout').disabled=!Object.keys(cart).length}
async function refresh(){items=await api('/api/products');sync();render();drawCart()}
function render(){
 $('categories').replaceChildren(...['All',...new Set(items.map(p=>p.category))].map(c=>{const b=button(c,()=>{category=c;render()});b.setAttribute('aria-pressed',String(c===category));return b}));
 const query=$('search').value.toLowerCase().trim();let visible=items.filter(p=>(category==='All'||p.category===category)&&(p.name+' '+p.description).toLowerCase().includes(query));
 if($('sort').value==='low') visible.sort((a,b)=>a.price-b.price);if($('sort').value==='high')visible.sort((a,b)=>b.price-a.price);
 $('result-count').textContent=visible.length+' product'+(visible.length===1?'':'s');
 $('products').replaceChildren();
 if(!visible.length){$('products').append(node('p','No products match your search.','empty'));return}
 for(const p of visible){const card=node('article',undefined,'product'),art=node('div',undefined,'product-art photo photo-'+p.photo);art.setAttribute('role','img');art.setAttribute('aria-label',p.name);art.append(node('span',p.stock===0?'Sold out':p.category,'tag'));
 const info=node('div',undefined,'product-info');info.append(node('h3',p.name),node('p',p.description));const row=node('div',undefined,'price-row'),b=button(p.stock?'Add +':'Sold out',()=>change(p.id,1),'add');b.disabled=p.stock===0;row.append(node('b',money(p.price)),b);info.append(row);card.append(art,info);$('products').append(card)}
}
function change(id,delta){const p=items.find(x=>x.id===id);if(!p)return;const next=(cart[id]||0)+delta;if(next>p.stock||next>99){toast('Available stock limit reached');return}if(next<=0)delete cart[id];else cart[id]=next;sync();drawCart();if(delta>0)toast(p.name+' added to bag')}
function drawCart(){const root=$('cart-lines');root.replaceChildren();if(!Object.keys(cart).length){root.append(node('p','Your bag is empty. Explore the collection to get started.','empty'));return}
 for(const p of items.filter(p=>cart[p.id])){const line=node('div',undefined,'cart-line'),thumb=node('div',undefined,'thumb photo photo-'+p.photo);thumb.setAttribute('aria-hidden','true');const info=node('div');info.append(node('strong',p.name),node('small',money(p.price)+' each'));const q=node('div',undefined,'quantity');const minus=button('−',()=>change(p.id,-1)),plus=button('+',()=>change(p.id,1));minus.setAttribute('aria-label','Remove one '+p.name);plus.setAttribute('aria-label','Add one '+p.name);plus.disabled=cart[p.id]>=p.stock;q.append(minus,node('span',String(cart[p.id])),plus);info.append(q);const total=node('div');total.append(node('strong',money(p.price*cart[p.id])),button('Remove',()=>{delete cart[p.id];sync();drawCart()},'remove'));line.append(thumb,info,total);root.append(line)}
}
$('search').oninput=render;$('sort').onchange=render;
$('cart-open').onclick=()=>{$('cart').showModal();drawCart()};
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>$(b.dataset.close).close());
$('checkout').onclick=()=>{if(!Object.keys(cart).length)return;$('cart').close();$('checkout-status').textContent='';$('checkout-dialog').showModal()};
$('checkout-form').onsubmit=async e=>{e.preventDefault();const b=e.submitter;b.disabled=true;$('checkout-status').textContent='Placing demo order…';try{const payload=Object.fromEntries(new FormData(e.target));payload.items=Object.entries(cart).map(([id,quantity])=>({id:Number(id),quantity}));const result=await api('/api/orders',payload);lastOrder=result.id;cart={};sync();e.target.reset();$('checkout-dialog').close();$('track-form').elements.id.value=lastOrder;$('tracking').showModal();showOrder(result);toast('Order placed successfully');try{await refresh();showOrder(await api('/api/orders/lookup',{id:lastOrder}))}catch(err){toast('Order placed. Reload to refresh inventory.')}}catch(err){$('checkout-status').textContent=err.message;try{await refresh()}catch{}}finally{b.disabled=false}};
function showOrder(o){const r=$('tracking-result');r.replaceChildren(node('h3','Order '+o.status),node('p','Reference: '+o.id),node('p','Total: '+money(o.total)));if(o.items)for(const i of o.items)r.append(node('p',i.quantity+' × '+i.name+' · '+money(i.unit_price*i.quantity)));if(o.status==='Placed')r.append(button('Cancel order',async()=>{if(!confirm('Cancel this demo order and restore inventory?'))return;try{showOrder(await api('/api/orders/cancel',{id:o.id}));await refresh()}catch(err){r.append(node('p',err.message))}},'secondary'));r.append(node('p','Keep this private order reference to check status later.','muted'))}
$('find-order').onclick=()=>{$('track-form').elements.id.value=lastOrder;$('tracking-result').replaceChildren();$('tracking').showModal()};
$('track-form').onsubmit=async e=>{e.preventDefault();let id=e.target.elements.id.value.trim();try{const o=await api('/api/orders/lookup',{id});lastOrder=id;sync();showOrder(o)}catch(err){$('tracking-result').textContent=err.message}};
refresh().catch(e=>{$('products').replaceChildren(node('p','Unable to load catalog. Refresh to retry. '+e.message,'empty'))});
