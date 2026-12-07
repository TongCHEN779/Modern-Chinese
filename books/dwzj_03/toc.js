(function(){var D=[["l","p01.html","序言"],["l","p02.html","第一章 昭帝之死"],["l","p03.html","第二章 群臣议立，咸持广陵"],["l","p04.html","第三章 旋立旋废：刘贺究竟做错了什么"],["l","p05.html","第四章 病已龙飞：震撼千古的传奇"],["l","p06.html","第五章 诏求故剑：青年天子心机重"],["l","p07.html","第六章 君臣角力，霍家终得位"],["l","p08.html","第七章 宣帝亲政，政坛波涛汹涌"],["l","p09.html","第八章 清算霍氏，党羽忧惧"],["l","p10.html","第九章 承敝通变：《谷梁》之学受推崇"],["l","p11.html","第十章 王霸并用，遂成中兴"],["l","p12.html","第十一章 喜谄恶讥，善政之累"],["l","p13.html","第十二章 快意恩仇，独步天下"],["l","p14.html","结语：杜鄠浪子兮，功业何盛"],["l","p15.html","参考文献"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
