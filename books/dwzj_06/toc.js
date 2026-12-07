(function(){var D=[["l","p01.html","绪言"],["l","p02.html","第一章 动荡的社会背景"],["l","p03.html","第二章 家世源流及其青少年时代"],["l","p04.html","第三章 陈留起兵到中原始逐鹿"],["l","p05.html","第四章 迎帝都许"],["l","p06.html","第五章 推行屯田"],["l","p07.html","第六章 初试“挟天子以令诸侯”"],["l","p08.html","第七章 平定袁绍父子和北征乌桓"],["l","p09.html","第八章 兵败赤壁"],["l","p10.html","第九章 外备边防，内固权力"],["l","p11.html","第十章 西征马超与韩遂"],["l","p12.html","第十一章 军败叹赞孙仲谋"],["l","p13.html","第十二章 得陇不复望蜀"],["l","p14.html","第十三章 封公建国，晋爵为王"],["l","p15.html","第十四章 联吴击关羽"],["l","p16.html","第十五章 尚礼崇法，不信天命"],["l","p17.html","第十六章 用人重谋，举贤勿拘品行"],["l","p18.html","第十七章 抑制兼并，改革租税制度"],["l","p19.html","第十八章 整顿风俗，倡办教育"],["l","p20.html","第十九章 文学贡献"],["l","p21.html","第二十章 多才多艺及其谲诈性格"],["l","p22.html","第二十一章 妻妾及子女"],["l","p23.html","第二十二章 今古论曹评议"],["l","p24.html","主要参考书目"],["l","p25.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
