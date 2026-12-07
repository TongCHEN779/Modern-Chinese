(function(){var D=[["l","p01.html","第一章 家世、时代与成长"],["l","p02.html","第二章 军旅生涯"],["l","p03.html","第三章 “陈桥兵变”与“杯酒释兵权”"],["l","p04.html","第四章 统一战争"],["l","p05.html","第五章 朝廷与地方"],["l","p06.html","第六章 皇帝与文臣武将"],["l","p07.html","第七章 国计民生"],["l","p08.html","第八章 铁衣士：文治与法制"],["l","p09.html","第九章 文伟：文化的成就与土壤"],["l","p10.html","第十章 金匮之盟与烛影斧声"],["l","p11.html","第十一章 “官家”时代的宋太祖"],["l","p12.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
