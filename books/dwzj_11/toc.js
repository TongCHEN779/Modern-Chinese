(function(){var D=[["l","p01.html","引言"],["l","p02.html","第一章 显赫家世 少年时代"],["l","p03.html","第二章 风流蕴藉 青年时代"],["l","p04.html","第三章 阴谋夺宗 弑父继统"],["l","p05.html","第四章 大兴工役 虐用民力"],["l","p06.html","第五章 大修文治 厘定制度"],["l","p07.html","第六章 天子风韵 权力意志"],["l","p08.html","第七章 方勤远略 威振八纮"],["l","p09.html","第八章 三征高丽 四海糜沸"],["l","p10.html","第九章 众叛亲离 天下土崩"],["l","p11.html","第十章 亡隋之辙 殷鉴不远"],["l","p12.html","结语 莫道有才能治国 须知亡国亦由才"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
