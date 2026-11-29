(function(){var D=[["l","p01.html","略例"],["l","p02.html","导言"],["l","p03.html","第一章 古代史官概述"],["l","p04.html","第二章 古代之史家与史籍"],["l","p05.html","第三章 司马迁与班固之史学"],["l","p06.html","第四章 魏晋南北朝以迄唐初私家修史之始末"],["l","p07.html","第五章 汉以后之史官制度"],["l","p08.html","第六章 唐宋以来设馆修史之始末"],["l","p09.html","第七章 唐宋以来之私修诸史"],["l","p10.html","第八章 刘知几与章学诚之史学"],["l","p11.html","第九章 清代史家之成就"],["l","p12.html","第十章 最近史学之趋势"],["l","p13.html","结论"],["l","p14.html","金毓黻先生学术年表"],["l","p15.html","中国史学史研究的创始之作——重读金毓黻著《中国史学史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
