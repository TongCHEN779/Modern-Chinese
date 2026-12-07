(function(){var D=[["l","p01.html","序言"],["l","p02.html","第一章 储位斗争的胜利者"],["l","p03.html","第二章 “雍正改元，政治一新”的指导思想"],["l","p04.html","第三章 迭兴阿、塞、年、隆诸狱"],["l","p05.html","第四章 改革赋役，整顿吏治"],["l","p06.html","第五章 实行重农抑末的政策"],["l","p07.html","第六章 围绕士人的矛盾和政治斗争"],["l","p08.html","第七章 军机处的创建和奏折制度的确立"],["l","p09.html","第八章 改革旗务和处理满汉矛盾"],["l","p10.html","第九章 西南改土归流与西北两路用兵"],["l","p11.html","第十章 惴惴于民间的反抗运动"],["l","p12.html","第十一章 对外关系与对外贸易政策"],["l","p13.html","第十二章 文化思想与政策"],["l","p14.html","第十三章 用人、待人和宠臣"],["l","p15.html","第十四章 才识、性格与作风"],["l","p16.html","第十五章 生活、辞世与政治的延续"],["l","p17.html","第十六章 总结：雍正和他的时代"],["l","p18.html","附录"],["l","p19.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
