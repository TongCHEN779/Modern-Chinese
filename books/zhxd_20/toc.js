(function(){var D=[["l","p01.html","吕思勉序"],["l","p02.html","自序"],["l","p03.html","第一章 西周史略"],["l","p04.html","第二章 从西周到春秋时的经济和社会情形"],["l","p05.html","第三章 从西周到春秋时的政治制度和宗教学术"],["l","p06.html","第四章 种族疆域与列国世系追述"],["l","p07.html","第五章 黄河下游诸国的争雄"],["l","p08.html","第六章 齐桓称霸前的国际形势"],["l","p09.html","第七章 齐桓公的霸业"],["l","p10.html","第八章 秦晋的崛起与晋文称霸前的国际形势"],["l","p11.html","第九章 城濮之战与晋文襄的霸业"],["l","p12.html","第十章 楚的强盛与狄的衰亡"],["l","p13.html","第十一章 晋国的复霸"],["l","p14.html","第十二章 弭兵之约的完成与中原弭兵时期各国内政的变迁"],["l","p15.html","第十三章 社会制度的变迁"],["l","p16.html","第十四章 孔子的出现"],["l","p17.html","第十五章 北方政局的终结"],["l","p18.html","第十六章 南方的混战与吴的衰亡"],["l","p19.html","第十七章 春秋史结论"],["l","p20.html","知非简谱"],["l","p21.html","童书业著述目录"],["l","p22.html","童书业和他的《春秋史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
