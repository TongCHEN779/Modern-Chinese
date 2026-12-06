(function(){var D=[["l","p001.html","在沉默中了解完整（得奖感言·代序）"],["l","p002.html","1"],["l","p003.html","2"],["l","p004.html","3"],["l","p005.html","4"],["l","p006.html","5"],["l","p007.html","6"],["l","p008.html","7"],["l","p009.html","附录之一 决审会议记实（林文珮 记录整理）"],["l","p010.html","附录之二 我看《沉默之岛》（姚一苇）"],["l","p011.html","附录之三 与沉默之岛对话（东年）"],["l","p012.html","附录之四 不肯沉默的心（爱亚）"],["l","p013.html","苏伟贞创作年表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
