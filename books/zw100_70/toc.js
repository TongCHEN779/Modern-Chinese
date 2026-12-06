(function(){var D=[["l","p001.html","冬阳·童年·骆驼队"],["l","p002.html","惠安馆"],["l","p003.html","我们看海去"],["l","p004.html","兰姨娘"],["l","p005.html","驴打滚儿"],["l","p006.html","爸爸的花儿落了，我也不再是小孩子"],["l","p007.html","后记"],["g","延伸阅读"],["l","p008.html","虎坊桥"],["l","p009.html","北平漫笔(节选)"],["l","p010.html","苦念北平"],["l","p011.html","骑毛驴儿逛白云观"],["l","p012.html","在胡同里长大"],["l","p013.html","窃读记"],["l","p014.html","童心愚骏——回忆写《城南旧事》"],["l","p015.html","超越悲欢的童年"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
