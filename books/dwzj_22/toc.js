(function(){var D=[["l","p01.html","开头的话"],["l","p02.html","第一章 青少年时代"],["l","p03.html","第二章 训兵待举"],["l","p04.html","第三章 起兵靖难，巩固后方"],["l","p05.html","第四章 转守为攻，直取金陵"],["l","p06.html","第五章 南京称帝"],["l","p07.html","第六章 加强中央集权"],["l","p08.html","第七章 经营边疆"],["l","p09.html","第八章 四方宾服"],["l","p10.html","第九章 下安南和征漠北"],["l","p11.html","第十章 文治有成"],["l","p12.html","第十一章 屡兴大工"],["l","p13.html","第十二章 治国得失"],["l","p14.html","第十三章 家庭生活和立储之争"],["l","p15.html","第十四章 思想、才识和一生功过"],["l","p16.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
