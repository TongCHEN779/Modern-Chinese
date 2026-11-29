(function(){var D=[["g","上篇 北平生活费之分析"],["l","p01.html","序言"],["l","p02.html","第一章 绪论"],["l","p03.html","第二章 调查之范围与步骤"],["l","p04.html","第三章 名词之解释"],["l","p05.html","第四章 工人家庭之普通情形"],["l","p06.html","第五章 收入与支出"],["l","p07.html","第六章 食品消费"],["l","p08.html","第七章 住宅家具与衣服"],["l","p09.html","第八章 人力车夫"],["l","p10.html","第九章 小学教员"],["l","p11.html","附录"],["g","下篇 社会研究与评论补编"],["l","p12.html","北京人力车夫之生活情形"],["l","p13.html","中国目下的失业问题"],["l","p14.html","中国劳工生活程度"],["l","p15.html","贫穷与人口问题"],["l","p16.html","新贫民"],["l","p17.html","社会调查"],["l","p18.html","社会的研究"],["l","p19.html","社会科学研究的名词与单位问题"],["g","卷末附文"],["l","p20.html","陶孟和先生学术年表"],["l","p21.html","在平民生活里探索社会问题"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
