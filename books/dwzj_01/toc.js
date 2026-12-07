(function(){var D=[["l","p01.html","序言"],["l","p02.html","第一章 家世篇：声名显赫的霸王之胄"],["l","p03.html","第二章 孺子篇：承继宗祧的少年君王"],["l","p04.html","第三章 亲政篇：图谋帝业的大国霸主"],["l","p05.html","第四章 统一篇：横扫六合的天下共主"],["l","p06.html","第五章 称帝篇：集先秦各种君权观念之大成的始皇帝"],["l","p07.html","第六章 思想篇：偏爱法家的“杂家”君主"],["l","p08.html","第七章 制度篇：确立中央集权政治制度的“圣王”(一)"],["l","p09.html","第八章 制度篇：确立中央集权政治制度的“圣王”(二)"],["l","p10.html","第九章 社会篇：改造并重构等级秩序的国家元首"],["l","p11.html","第十章 经济篇：富有天下的最高统治者"],["l","p12.html","第十一章 法制篇：中国古代首屈一指的“法治”帝王"],["l","p13.html","第十二章 工程篇：前无古人的工程皇帝"],["l","p14.html","第十三章 生活篇：享御称尊的大秦天子"],["l","p15.html","第十四章 骄奢篇：为祸一世的暴虐君王"],["l","p16.html","第十五章 结局篇：二世而亡的大秦帝国"],["l","p17.html","第十六章 史评篇：千秋功罪任人评说的秦始皇"],["l","p18.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
