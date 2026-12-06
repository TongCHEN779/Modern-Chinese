(function(){var D=[["l","p001.html","赘序（阿城）"],["l","p002.html","时移事往"],["l","p003.html","有人怕鬼"],["l","p004.html","无情刀"],["l","p005.html","想我眷村的兄弟们"],["l","p006.html","从前从前有个浦岛太郎"],["l","p007.html","预知死亡纪事"],["l","p008.html","拉曼查志士"],["l","p009.html","古都"],["l","p010.html","一则老灵魂——朱天心小说里的时间角力（张大春）"],["l","p011.html","记忆之书（骆以军）"],["l","p012.html","《古都》·废墟·桃花源外（唐小兵）"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
