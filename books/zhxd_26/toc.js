(function(){var D=[["l","p01.html","第三版自序"],["l","p02.html","第八版自序"],["l","p03.html","《人心与人生》自序"],["l","p04.html","第一章 绪论"],["l","p05.html","第二章 如何是东方化？如何是西方化？（上）"],["l","p06.html","第三章 如何是东方化？如何是西方化？（下）"],["l","p07.html","第四章 西洋中国印度三方哲学之比观"],["l","p08.html","第五章 世界未来之文化与我们今日应持的态度"],["l","p09.html","遗补"],["l","p10.html","自序"],["l","p11.html","著者告白一"],["l","p12.html","著者告白二"],["l","p13.html","1980年著者跋记"],["l","p14.html","附录一 《东西文化及其哲学》导言"],["l","p15.html","附录二 我对人类心理认识前后转变不同"],["l","p16.html","商务印书馆1999年版编后"],["l","p17.html","梁漱溟先生学术年表"],["l","p18.html","梁漱溟《东西文化及其哲学》解读"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
