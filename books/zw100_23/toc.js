(function(){var D=[["g","第一篇 苦楝花开的时节"],["l","p001.html","苦楝花开的时节"],["l","p002.html","浊流"],["l","p003.html","苦斗"],["l","p004.html","暴风雨的季节"],["g","第二篇 留学生涯"],["l","p005.html","留学生涯"],["l","p006.html","异国之花"],["l","p007.html","无可救药的人群"],["l","p008.html","新生活"],["g","第三篇 紫金山麓"],["l","p009.html","紫金山麓"],["l","p010.html","狂欢之夜"],["l","p011.html","幽禁"],["l","p012.html","再会吧！大陆！"],["g","第四篇 团圞"],["l","p013.html","团圞"],["l","p014.html","“圣战”的爆发"],["l","p015.html","慈母之死"],["l","p016.html","重逢"],["g","第五篇 日美战争"],["l","p017.html","日美战争"],["l","p018.html","新职"],["l","p019.html","如此协会"],["l","p020.html","高风亮节"],["l","p021.html","豺狼大本营"],["l","p022.html","“皇民派”的悲哀"],["l","p023.html","恶梦初醒"],["l","p024.html","牺牲"],["l","p025.html","疯狂"],["g","附录"],["l","p026.html","本篇概略"],["l","p027.html","试评《亚细亚的孤儿》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
