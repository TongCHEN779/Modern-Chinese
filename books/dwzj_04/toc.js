(function(){var D=[["l","p01.html","引言"],["l","p02.html","第一章 愁日夕阳中的西汉皇朝"],["l","p03.html","第二章 王氏外戚集团的崛起"],["l","p04.html","第三章 脱颖而出的王莽"],["l","p05.html","第四章 南阳蛰居"],["l","p06.html","第五章 迈向极峰"],["l","p07.html","第六章 命运多舛的“新政”"],["l","p08.html","第七章 王莽的思想与性格"],["l","p09.html","第八章 新朝新贵众生相"],["l","p10.html","第九章 无事生非"],["l","p11.html","第十章 汹涌澎湃的反抗浪潮"],["l","p12.html","第十一章 逆流挣扎 众叛亲离"],["l","p13.html","第十二章 死无葬身之地"],["l","p14.html","第十三章 历史的灾难与补偿"],["l","p15.html","第十四章 功过任评说"],["l","p16.html","附录 王莽生平大事年表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
