#%%
'''
目录
1.打开网页并登录
2.定义函数
3.需要爬取的网页
4.利用excel处理不规则的月份数据，按月绘制柱状图，研究话题热度
5.对比游戏发行前后的贴子数
6.词频统计
7.词频可视化
'''



#%%
import helium as hl
import codecs
from lxml import etree
import time
import random
from selenium.webdriver.common.by import By 
from pyecharts import options as opts
import pandas as pd
from collections import Counter
import os
import thulac
from pyecharts.charts import Bar,Page

#%% ***1.打开网页并登录***
driver=hl.start_chrome('https://www.xiaoheihe.cn/app/search?q=%E5%8F%8C%E5%BD%B1%E5%A5%87%E5%A2%83')

#请登录后再运行下面的代码爬取评论

#%% ***2.定义函数***
def run(url): #滚屏
    hl.go_to(url)
    max_scroll = 5        # 最大滚动次数（避免无限循环）
    count = 0
    previous_item_count = 0
    while count < max_scroll:
        # 滚动到页面底部
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(random.uniform(1, 3))
        
        # 检查是否有新内容加载（示例：检查数据容器长度）
        new_items = driver.find_elements(By.CLASS_NAME, "hb-cpt__bbs-list-content")
        if len(new_items) == previous_item_count:
            break  # 无新内容则终止
        previous_item_count = len(new_items)
        
        count += 1 

    extract()


def to_file(list, path):
    import codecs
    with codecs.open(path + '双影奇境评论.txt', 'a+', 'utf-8') as t2:
        for item in list:
            # 清理每个字段：移除回车换行，同时替换制表符（因为我们要用制表符做分隔符）
            cleaned_fields = []
            for field in item:
                # 假设field是字符串，如果不是，先转换成字符串
                if not isinstance(field, str):
                    field = str(field)
                # 替换掉可能干扰的字符
                field = field.replace('\r', ' ').replace('\n', ' ').replace('\t', '    ')
                cleaned_fields.append(field)
            # 用制表符连接，然后加上换行符（使用\r\n）
            line = '\t'.join(cleaned_fields) + '\r\n'
            t2.write(line)



def extract():
    url=driver.current_url
    e1=driver.page_source
    e2=etree.HTML(e1)
    e3=e2.xpath('//div[@class="general search-result__list"]/div[@class="search-result__link"]')

    z=[]
    for i in e3:

        z0=''.join(i.xpath('.//a[@class="hb-cpt__bbs-content hb-cpt__bbs-list-content"]//div[@class="bbs-list-content__header"]//a[@class="header__user"]//p[@class="list-content__username"]//text()'))#评论人

        z1=''.join(i.xpath('.//a[@class="hb-cpt__bbs-content hb-cpt__bbs-list-content"]//div[@class="bbs-content__title"]//text()'))#评论标题

        z2=''.join(i.xpath('.//a[@class="hb-cpt__bbs-content hb-cpt__bbs-list-content"]//div[@class="bbs-content__content"]//text()'))#评论内容

        z3=''.join(i.xpath('.//a[@class="hb-cpt__bbs-content hb-cpt__bbs-list-content"]//div[@class="bbs-content__bottom-line"]//div[@class="content-list__bottom-line--modify"]//text()'))#时间


        z.append([url,z0,z1,z2,z3])
    to_file(z,'your path/')

#%% ***3.需要爬取的网页***
urls=['https://www.xiaoheihe.cn/app/search?q=%E5%8F%8C%E5%BD%B1%E5%A5%87%E5%A2%83']
for url in urls:
    run(url)


#%% ***4.利用excel处理不规则的月份数据，按月绘制柱状图，研究话题热度***
data=pd.read_excel('your path/双影奇境评论.xlsx','sheet1')['发表时间']
data.describe()

data = pd.to_datetime(data, errors="coerce")  # 直接操作Series
data = data.dropna()

data_count = data.dt.to_period("M").value_counts().sort_index()
data_count.index = data_count.index.astype(str)

c = (
    Bar()
    .add_xaxis(data_count.index.values.tolist())
    .add_yaxis("小黑盒双影奇境帖子数", data_count.values.tolist())
    .set_global_opts(title_opts=opts.TitleOpts(title="", subtitle=""))
    .render('your path/双影奇境.html'))


#%% ***5.对比游戏发行前后的贴子数***
data_count1=0
data_count2=0

for i in data:
    if i < pd.Timestamp('2025-03-07'):
        data_count1 += 1
    else:
        data_count2 += 1

bar = (
    Bar()
    .add_xaxis(["3月7日前", "3月7日后"])  # x轴显示两个分类
    .add_yaxis("发行前后贴子数比较", [data_count1, data_count2])  # y轴显示两个变量的值
    .set_global_opts(title_opts=opts.TitleOpts(title=""))
    .render('your path/双影奇境发行前后贴子数比较.html')
)




#%% ***6.词频统计***
file_dir=os.listdir('your path/txt')

thu = thulac.thulac(user_dict='your path/自建词库.txt')  # 路径根据实际位置调整
#读入文件
for i in file_dir: #利用循环，批量对file_dir中的文件进行词频统计
    x1=codecs.open('your path/txt/'+i,'r','utf-8')
    i = i[:-4]  # 删除最后4个字符
    x2=x1.read()
    x1.close()
    #分词并词性标注
    x3=thu.cut(x2)
    x3_hashed = tuple(tuple(item) for item in x3)  
    x4 = Counter(x3_hashed)
    #统计词频

    y1=[]
    y2=[]
    y3=[]

    for j in x4:
        y1.append(x4[j])
        y2.append(list(j)[0])
        y3.append(list(j)[1])

    z2=pd.DataFrame({'分词':y2,'词频':y1,'词性':y3})
    z2=z2.sort_values(by='词频',ascending=False)
    z2.to_excel('your path/excel/'+i+'_词频统计.xlsx', sheet_name='Sheet1',index=False)


#%% ***7.词频可视化***
pos=['n','ni','np','ns','nz']

file_dir=os.listdir('your path/excel')
page = Page()
for i in file_dir:
    i1 = pd.read_excel('your path/excel/' + i, 'Sheet1')
    i2 = i1[i1['词性'].isin(pos)].iloc[0:15, :]
    i3 = (
        Bar()
        .add_xaxis(i2['分词'].to_list())
        .add_yaxis(i.replace('-词频统计.xlsx', ''), i2['词频'].to_list())
        .set_global_opts(
            title_opts=opts.TitleOpts(title="关注点"),
            xaxis_opts=opts.AxisOpts(
                axislabel_opts=opts.LabelOpts(interval=0, rotate=30)  # 关键设置：间隔0，旋转30度
            )
        )
    )
    page.add(i3)
page.render('your path/excel/游戏发行前后关注点对比.html') 

