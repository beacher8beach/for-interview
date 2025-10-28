#%%
import helium as hl
from bs4 import BeautifulSoup
import pandas as pd
import re
from selenium.webdriver.chrome.options import Options
import time
from datetime import datetime
import sys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os
from openai import OpenAI
def extract_price_data():
    """提取生猪价格数据的主函数"""
    # 定义不同时间段的配置
    period_configs = [
        {
            'start_year': 2017,
            'end_year': 2019,
            'start_month_func': lambda year: 1,
            'end_month_func': lambda y: 4 if y == 2019 else 12,
            'keyword_template': "{}月份广东省屠宰生猪及肉品供应情况（屠宰生猪及肉品价格{}年{}月报）",
        },
        {
            'start_year': 2019,
            'end_year': 2023,
            'start_month_func': lambda y: 5 if y == 2019 else 1,
            'end_month_func': lambda y: 6 if y == 2023 else 12,
            'keyword_template': "{}年{}月广东省生猪产销形势分析",
        },
        {
            'start_year': 2023,
            'end_year': datetime.now().year,
            'start_month_func': lambda y: 7 if y == 2023 else 1,
            'end_month_func': lambda y: datetime.now().month if y == datetime.now().year else 12,
            'keyword_template': "{}年{}月广东省屠宰生猪及肉品价格情况",
        }
    ]
    
    results = []
    
    for config in period_configs:
        period_results = extract_data_by_period(config)
        results.extend(period_results)
    
    return results


def extract_data_by_period(config):
    """根据配置提取指定时间段的数据"""
    results = []
    
    for year in range(config['start_year'], config['end_year'] + 1):
        start_month = config['start_month_func'](year)
        end_month = config['end_month_func'](year)
        
        for month in range(start_month, end_month + 1):
            if config['keyword_template'].count('{}') == 3:
                # 第一个时期：三个占位符，格式为 [月份, 年份, 月份]
                keyword = config['keyword_template'].format(month, year, month)
            else:
                # 其他时期：两个占位符 [年份, 月份]
                keyword = config['keyword_template'].format(year, month)
                
            result = process_single_month(year, month, config, keyword)
            if result:
                results.append(result)
    
    return results


def process_single_month(year, month, config,keyword):
    """处理单个月份的数据提取"""
    print(f"正在搜索: {keyword}")
    
    try:
        # 执行搜索操作
        perform_search(keyword)
        
        # 检查并处理搜索结果
        if hl.S(f'//a[contains(., "{keyword}")]').exists():
            hl.click(hl.S(f'//a[contains(., "{keyword}")]'))
            time.sleep(2.5)
            detail_page_source = driver.page_source
            soup = BeautifulSoup(detail_page_source, 'html.parser')
            article_div = soup.find('div', class_='article')

            data = {}
            
            if article_div:
                paragraphs = article_div.find_all('p')
                text_content = '\n'.join([p.get_text(strip=True) for p in paragraphs])
                data=ai_analyze_data(text_content,year,month)
                result = create_result_dict(year, month, keyword, data)
                print(f"成功获取 {year}年{month}月 数据: {data}")
                driver.close()  
                return result
            
            else:
                print(f"未在详情页找到 {year}年{month}月的数据")  
                driver.close()  
        else:
            print(f"未找到 {year}年{month}月 的数据")
            
    except Exception as e:
        handle_error(year, month, e)
    
    return None


def perform_search(keyword):
    """执行搜索操作"""
    search_input = hl.S('//input[@placeholder="关键词"]')
    hl.click(search_input)
    hl.write("", into=search_input)
    hl.write(keyword)
    hl.click('搜索')
    time.sleep(5)


def create_result_dict(year, month, keyword, data):
    """创建结果字典"""
    return {
        '年份': year,
        '月份': month,
        '生猪收购价(元/公斤)': data.get('生猪收购价'),
        '白条肉出厂价(元/公斤)': data.get('白条肉出厂价'),
        '生猪屠宰前平均重量(公斤)': data.get('生猪平均重量'),
        '数据来源': keyword
    }


def handle_error(year, month, error):
    """统一错误处理"""
    print(f"处理 {year}年{month}月 数据时出错: {error}")
    try:
        driver.get('https://search.gd.gov.cn/search/all/182?')
        time.sleep(3)
    except:
        pass


def save_to_excel(data, filename='猪肉价格数据.xlsx'):
    """
    将数据保存到Excel文件
    """
    if not data:
        print("没有数据可保存")
        return
    
    df = pd.DataFrame(data)
    
    # 设置列顺序
    columns = ['年份', '月份', '生猪收购价(元/公斤)', '白条肉出厂价(元/公斤)', 
               '生猪屠宰前平均重量(公斤)', '数据来源']
    
    # 只保留存在的列
    existing_columns = [col for col in columns if col in df.columns]
    
    # 保存到Excel
    try:
        df[existing_columns].to_excel(filename, index=False, engine='openpyxl')
        print(f"数据已保存到 {filename}")
    except Exception as e:
        print(f"保存Excel文件时出错: {e}")
        # 尝试保存为CSV
        try:
            csv_filename = filename.replace('.xlsx', '.csv')
            df[existing_columns].to_csv(csv_filename, index=False, encoding='utf-8-sig')
            print(f"数据已保存到 {csv_filename}")
        except Exception as e2:
            print(f"保存CSV文件时也出错: {e2}")

def ai_analyze_data(text_content,year,month):

    client = OpenAI(
        api_key=os.environ.get('DEEPSEEK_API_KEY'),
        base_url="https://api.deepseek.com")

    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "system", "content": "分析文本内容，为我找到{year}年{month}月广东省的生猪收购价、白条肉出厂价、生猪屠宰前平均重量，其中生猪收购价也叫做出栏价只需要按生猪收购价、白条肉出厂价、生猪屠宰前平均重量的顺序输出数字，不要任何多余的文字。若无则输出N/A。"},
            {"role": "user", "content": text_content},
        ],
        stream= False, 
        temperature=0.3,
        
    )
    data=to_dict(response.choices[0].message.content)
    # print(response.choices[0].message.content)

    return data

def to_dict(text):

    # 分割字符串并转换为浮点数列表
    values = [float(x) for x in text.split(',')]

    # 定义字典键（按顺序）
    keys = ["生猪收购价", "白条肉出厂价", "生猪平均重量"]

    # 通过 zip 函数创建键值对并生成字典
    result_dict = dict(zip(keys, values))

    return result_dict


def main():
    global driver
    try:
        # 配置Chrome选项
        chrome_options = Options()
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        # driver = hl.start_chrome('https://dara.gd.gov.cn/sjfb/szrpjg/content/post_4773894.html', options=chrome_options)

        # 启动浏览器
        print("正在启动浏览器...")
        driver = hl.start_chrome('https://search.gd.gov.cn/search/all/182?', options=chrome_options)
        time.sleep(15)

        # 提取数据
        print("开始提取数据...")
        price_data = extract_price_data()
        
        if price_data:
            # 保存到Excel
            save_to_excel(price_data)
            print(f"成功提取 {len(price_data)} 个月份的数据")
            
            # 显示提取的数据摘要
            print("\n提取的数据摘要:")
            for item in price_data:
                print(f"{item['年份']}年{item['月份']}月: "
                      f"收购价{item.get('生猪收购价(元/公斤)', 'N/A')}元/公斤, "
                      f"白条肉{item.get('白条肉出厂价(元/公斤)', 'N/A')}元/公斤, "
                      f"平均重量{item.get('生猪屠宰前平均重量(公斤)', 'N/A')}公斤")
        else:
            print("未找到任何数据")
            
    except Exception as e:
        print(f"程序出错: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # 确保浏览器关闭
        if 'driver' in globals():
            try:
                driver.quit()
                print("浏览器已关闭")
            except:
                pass

if __name__ == "__main__":
    main()


# %%
