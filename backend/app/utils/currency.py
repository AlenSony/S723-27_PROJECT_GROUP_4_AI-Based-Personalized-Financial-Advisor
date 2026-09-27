import locale

def format_inr(amount: float, include_decimals: bool = True) -> str:
    """Format an amount in INR with Indian digit grouping.
    
    Python's standard `,.2f` format specifier produces Western digit
    grouping (e.g. 100,000). This function produces Indian digit grouping
    (e.g. 1,00,000) using custom formatting to avoid locale dependency issues.
    """
    is_negative = amount < 0
    amount = abs(amount)
    
    if include_decimals:
        s = f"{amount:.2f}"
    else:
        s = f"{int(round(amount))}"
        
    parts = s.split('.')
    integer_part = parts[0]
    decimal_part = f".{parts[1]}" if len(parts) > 1 else ""
    
    # Apply Indian grouping: last 3 digits, then groups of 2
    if len(integer_part) > 3:
        last_3 = integer_part[-3:]
        remaining = integer_part[:-3]
        
        # Group remaining digits by 2
        groups = []
        while remaining:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
            
        groups.reverse()
        integer_part = ",".join(groups) + "," + last_3
        
    result = integer_part + decimal_part
    return f"-{result}" if is_negative else result
