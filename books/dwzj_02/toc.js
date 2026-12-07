(function(){var D=[["l","p01.html","前言"],["l","p02.html","第一章 传奇的少儿时代"],["l","p03.html","第二章 尊儒术 重法治 悉延百端之学"],["l","p04.html","第三章 施德治安定社会"],["l","p05.html","第四章 财政危机与经济改革措施"],["l","p06.html","第五章 政治体制改革"],["l","p07.html","第六章 外事四夷 教通四海"],["l","p08.html","第七章 文化、科技方面的贡献"],["l","p09.html","第八章 祭祀礼仪大典与方士、神仙"],["l","p10.html","第九章 晚年的形势与悔过"],["l","p11.html","第十章 汉武帝和他的臣下"],["l","p12.html","第十一章 后宫制度与淫侈生活"],["l","p13.html","第十二章 汉武帝的历史地位"],["l","p14.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
