(function(){var D=[["l","p01.html","序"],["l","p02.html","重印版序"],["l","p03.html","导论"],["l","p04.html","第一章 家族"],["l","p05.html","第二章 婚姻"],["l","p06.html","第三章 阶级"],["l","p07.html","第四章 阶级（续）"],["l","p08.html","第五章 巫术与宗教"],["l","p09.html","第六章 儒家思想与法家思想"],["l","p10.html","结论"],["l","p11.html","附录 中国法律之儒家化"],["l","p12.html","服制图"],["l","p13.html","瞿同祖先生学术年表"],["l","p14.html","社会史视野中的法律——瞿同祖访谈"],["l","p15.html","瞿同祖谈治学之道"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
