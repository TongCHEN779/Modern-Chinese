(function(){var D=[["l","p001.html","序：一种老去的声音"],["l","p002.html","小毕的故事"],["l","p003.html","伊甸不再"],["l","p004.html","最想念的季节"],["l","p005.html","叙前尘"],["l","p006.html","桃树人家有事"],["l","p007.html","炎夏之都"],["l","p008.html","柴师父"],["l","p009.html","尼罗河女儿"],["l","p010.html","红玫瑰呼叫你"],["l","p011.html","世纪末的华丽"],["l","p012.html","恍如昨日"],["l","p013.html","从《狂人日记》到《荒人手记》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
